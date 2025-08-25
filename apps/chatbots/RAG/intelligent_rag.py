import logging
import json
import openai
from typing import Dict, List, Any, Optional, Tuple, NamedTuple
from dataclasses import dataclass
from enum import Enum
from django.utils import timezone

logger = logging.getLogger(__name__)

class ResponseIntent(Enum):
    LIST_SUMMARY = "list_summary"
    DETAILED_INFO = "detailed_info"
    SPECIFIC_QUERY = "specific_query"
    COMPARISON = "comparison"
    GENERAL_INFO = "general_info"
    CLARIFICATION = "clarification"

class LanguageCode(Enum):
    ENGLISH = "en"
    SPANISH = "es"

@dataclass
class PreprocessingResult:
    detected_language: LanguageCode
    intent: ResponseIntent
    relevance_score: float
    should_respond: bool
    confidence: float
    reasoning: str

@dataclass  
class RAGContext:
    relevant_chunks: List[Dict[str, Any]]
    user_memory: List[str]
    conversation_history: List[Dict[str, str]]
    metadata: Dict[str, Any]

class IntelligentRAGProcessor:
    def __init__(self, openai_api_key: str, model: str = "gpt-4o-mini"):
        self.openai_api_key = openai_api_key
        self.model = model
        self.relevance_threshold = 0.7
        
        self.fallback_messages = {
            LanguageCode.ENGLISH: "Sorry, I couldn't find that information in the provided documents.",
            LanguageCode.SPANISH: "Lo siento, pero esta información está fuera del alcance del documento proporcionado."
        }
        
    def preprocess_query(self, user_message: str, context_available: bool = True) -> PreprocessingResult:
        try:
            openai.api_key = self.openai_api_key
            
            context_instruction = ""
            if context_available:
                context_instruction = """
IMPORTANT: Since relevant context chunks were found in the knowledge base, this suggests the query CAN likely be answered. 
Be more optimistic with relevance_score (typically 0.7-1.0 when context exists) and set should_respond: true unless the query is completely off-topic."""
            
            preprocessing_prompt = f"""You are an intelligent query preprocessor for a RAG system. Analyze the user's query and provide structured analysis.

USER QUERY: "{user_message}"
CONTEXT_AVAILABLE: {context_available}
{context_instruction}

Analyze and return ONLY a valid JSON object with this exact structure:
{{
    "detected_language": "en" or "es",
    "intent": "list_summary" | "detailed_info" | "specific_query" | "comparison" | "general_info" | "clarification", 
    "relevance_score": 0.0-1.0,
    "should_respond": true/false,
    "confidence": 0.0-1.0,
    "reasoning": "Brief explanation of analysis"
}}

INTENT DEFINITIONS:
- list_summary: User wants a brief list or overview (e.g., "What jobs are available?")
- detailed_info: User wants comprehensive details (e.g., "Tell me everything about DevOps role")
- specific_query: User asks about specific aspect (e.g., "What are AI engineer requirements?", "Who is John Doe?")
- comparison: User wants to compare items (e.g., "Compare DevOps vs AI roles")
- general_info: User asks about general company/document info
- clarification: User needs explanation or clarification

SCORING RULES:
- When context_available=true: relevance_score should typically be 0.7-1.0 (optimistic)
- When context_available=false: relevance_score should be more conservative 0.3-0.6
- should_respond: false only if query is completely off-topic (like asking about weather when document is about jobs)
- confidence: How confident you are in your analysis (0.0-1.0)

Return only the JSON, no other text:"""

            logger.info(f"Preprocessing query: '{user_message[:50]}...' (context_available: {context_available})")
            
            response = openai.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": preprocessing_prompt}],
                max_tokens=200,
                temperature=0.1
            )
            
            result_json = response.choices[0].message.content.strip()
            logger.info(f"Raw preprocessing response: {result_json}")
            
            if "```json" in result_json:
                result_json = result_json.split("```json")[1].split("```")[0].strip()
            elif "```" in result_json:
                result_json = result_json.split("```")[1].split("```")[0].strip()
            
            result_data = json.loads(result_json)
            
            preprocessing_result = PreprocessingResult(
                detected_language=LanguageCode.ENGLISH if result_data["detected_language"] == "en" else LanguageCode.SPANISH,
                intent=ResponseIntent(result_data["intent"]),
                relevance_score=float(result_data["relevance_score"]),
                should_respond=bool(result_data["should_respond"]),
                confidence=float(result_data["confidence"]),
                reasoning=result_data["reasoning"]
            )
            
            logger.info(f"Preprocessing result: Language={preprocessing_result.detected_language.value}, "
                       f"Intent={preprocessing_result.intent.value}, "
                       f"Relevance={preprocessing_result.relevance_score:.2f}, "
                       f"Should_respond={preprocessing_result.should_respond}")
            
            return preprocessing_result
                
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            logger.error(f"Failed to parse preprocessing result: {e}")
            logger.error(f"Raw response: {result_json}")
            
            return self._fallback_analysis(user_message, context_available)
                
        except Exception as e:
            logger.error(f"Preprocessing failed: {str(e)}")
            return self._fallback_analysis(user_message, context_available)
    
    def _fallback_analysis(self, user_message: str, context_available: bool = True) -> PreprocessingResult:
        spanish_words = ['qué', 'cuál', 'cómo', 'dónde', 'cuándo', 'por', 'para', 'de', 'la', 'el', 'es', 'está']
        text_lower = user_message.lower()
        spanish_count = sum(1 for word in spanish_words if word in text_lower)
        
        detected_lang = LanguageCode.SPANISH if spanish_count > 0 else LanguageCode.ENGLISH
        
        relevance_score = 0.8 if context_available else 0.5
        
        return PreprocessingResult(
            detected_language=detected_lang,
            intent=ResponseIntent.GENERAL_INFO,
            relevance_score=relevance_score,
            should_respond=True,
            confidence=0.5,
            reasoning="Fallback analysis due to preprocessing failure"
        )
    
    def generate_intelligent_response(self, 
                                    user_message: str,
                                    preprocessing: PreprocessingResult,
                                    rag_context: RAGContext,
                                    chatbot_personality: str) -> str:
        
        if not preprocessing.should_respond:
            fallback_msg = self.fallback_messages[preprocessing.detected_language]
            logger.info(f"Returning fallback message due to should_respond=False: {preprocessing.relevance_score}")
            return fallback_msg
        
        if not rag_context.relevant_chunks:
            fallback_msg = self.fallback_messages[preprocessing.detected_language]
            logger.info("No relevant chunks found, returning fallback message")
            return fallback_msg
        
        try:
            openai.api_key = self.openai_api_key
            
            context_text = "\n\n".join([chunk.get("text", "") for chunk in rag_context.relevant_chunks])
            
            logger.info(f"Context being sent to GPT (first 300 chars): {context_text[:300]}...")
            logger.info(f"Total context length: {len(context_text)} characters")
            logger.info(f"Number of chunks: {len(rag_context.relevant_chunks)}")
            
            logger.info(f"🔍 DETAILED CHUNK ANALYSIS:")
            for i, chunk in enumerate(rag_context.relevant_chunks[:3]):
                logger.info(f"   Chunk {i+1}: '{chunk.get('text', '')[:150]}...'")
                logger.info(f"   Source: {chunk.get('source_type')}, ID: {chunk.get('datasource_id')}, Score: {chunk.get('score', 0):.3f}")
            
            user_memory_text = "\n".join([f"• {msg}" for msg in rag_context.user_memory]) if rag_context.user_memory else "No previous interactions."
            
            language_instruction = self._get_language_instruction(preprocessing.detected_language)
            
            intent_instruction = self._get_intent_instruction(preprocessing.intent, preprocessing.detected_language)
            
            intelligent_prompt = f"""{language_instruction}

ROLE: You are a helpful assistant. Your primary job is to answer questions using the specific information provided below.

CHATBOT PERSONALITY (use as general guidance):
{chatbot_personality}

IMPORTANT: You must answer based on the SPECIFIC INFORMATION provided below, not your general knowledge.

=== KNOWLEDGE BASE INFORMATION ===
{context_text}
=== END OF KNOWLEDGE BASE ===

USER'S PREVIOUS CONTEXT:
{user_memory_text}

USER'S CURRENT QUESTION: "{user_message}"

INSTRUCTIONS:
1. Answer the user's question using ONLY the specific information provided in the knowledge base above
2. Use the ACTUAL content and details from the knowledge base - do not create generic responses
3. Be specific and reference actual facts, data, names, numbers, or details from the provided information
4. If the user asks about something not covered in the knowledge base, politely say "I don't have that specific information in my knowledge base"
5. Stay true to the information provided - do not embellish or add details not present in the knowledge base
6. Maintain the chatbot personality while being factual and accurate

DETECTED INTENT: {preprocessing.intent.value}
RESPONSE GUIDANCE: {intent_instruction}

Now answer the question using the specific information from the knowledge base:"""

            logger.info(f"Sending request to GPT for high-relevance query (score: {preprocessing.relevance_score:.2f})")
            
            logger.info(f"🔍 FULL PROMPT BEING SENT TO GPT:")
            logger.info(f"   📝 Prompt Length: {len(intelligent_prompt)} characters")
            logger.info(f"   📝 Chatbot Personality: {chatbot_personality[:200]}...")
            logger.info(f"   📝 Context Preview: {context_text[:300]}...")
            logger.info(f"   📝 Full Prompt: {intelligent_prompt}")
            
            response = openai.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": intelligent_prompt}],
                max_tokens=600,
                temperature=0.4,
                top_p=0.9,
                frequency_penalty=0.1,
                presence_penalty=0.1
            )
            
            generated_response = response.choices[0].message.content.strip()
            
            logger.info(f"🤖 GPT RESPONSE GENERATED:")
            logger.info(f"   ✅ Intent: {preprocessing.intent.value}")
            logger.info(f"   ✅ Language: {preprocessing.detected_language.value}")
            logger.info(f"   ✅ Response Length: {len(generated_response)} characters")
            logger.info(f"   ✅ Response Preview: {generated_response[:150]}...")
            logger.info(f"   ✅ Full Response: {generated_response}")
            
            if generated_response == self.fallback_messages[preprocessing.detected_language] and preprocessing.relevance_score >= 0.8:
                logger.warning(f"GPT returned fallback despite high relevance ({preprocessing.relevance_score:.2f}). This might indicate an issue with the context chunks.")
                logger.warning(f"Context preview: {context_text[:200]}...")
                
                direct_prompt = f"""{language_instruction}

You are a helpful assistant. Based on the following information, answer the user's question as best as you can:

AVAILABLE INFORMATION:
{context_text}

USER QUESTION: "{user_message}"

Provide a helpful response based on the available information. If you cannot find a complete answer, provide what information you can and explain what might be missing."""

                logger.info("Attempting direct response approach for high-relevance query")
                
                direct_response = openai.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": direct_prompt}],
                    max_tokens=400,
                    temperature=0.3
                )
                
                direct_generated = direct_response.choices[0].message.content.strip()
                logger.info(f"Direct approach response: {direct_generated[:100]}...")
                
                return direct_generated
            
            return generated_response
            
        except Exception as e:
            logger.error(f"Response generation failed: {str(e)}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            return self.fallback_messages[preprocessing.detected_language]
    
    def _get_language_instruction(self, language: LanguageCode) -> str:
        if language == LanguageCode.SPANISH:
            return """IDIOMA DE RESPUESTA: Debes responder EXCLUSIVAMENTE en ESPAÑOL. Usa gramática, vocabulario y expresiones en español correctos. Nunca uses palabras en inglés."""
        else:
            return """RESPONSE LANGUAGE: You must respond EXCLUSIVELY in ENGLISH. Use proper English grammar, vocabulary, and expressions."""
    
    def _get_intent_instruction(self, intent: ResponseIntent, language: LanguageCode) -> str:
        
        if language == LanguageCode.SPANISH:
            instructions = {
                ResponseIntent.LIST_SUMMARY: "Proporciona una lista concisa y organizada. Usa viñetas o numeración.",
                ResponseIntent.DETAILED_INFO: "Proporciona información completa y detallada sobre el tema solicitado.",
                ResponseIntent.SPECIFIC_QUERY: "Responde específicamente a la pregunta con información precisa y relevante.",
                ResponseIntent.COMPARISON: "Compara los elementos solicitados de manera clara y estructurada.",
                ResponseIntent.GENERAL_INFO: "Proporciona información general y contextual sobre el tema.",
                ResponseIntent.CLARIFICATION: "Explica claramente el concepto o tema para mejor comprensión."
            }
        else:
            instructions = {
                ResponseIntent.LIST_SUMMARY: "Provide a concise, organized list. Use bullets or numbering.",
                ResponseIntent.DETAILED_INFO: "Provide comprehensive and detailed information about the requested topic.",
                ResponseIntent.SPECIFIC_QUERY: "Answer specifically to the question with precise and relevant information.",
                ResponseIntent.COMPARISON: "Compare the requested items in a clear and structured manner.",
                ResponseIntent.GENERAL_INFO: "Provide general and contextual information about the topic.",
                ResponseIntent.CLARIFICATION: "Clearly explain the concept or topic for better understanding."
            }
        
        return instructions.get(intent, instructions[ResponseIntent.GENERAL_INFO])
    
    def calculate_context_relevance(self, user_message: str, retrieved_chunks: List[Dict[str, Any]]) -> float:
        if not retrieved_chunks:
            logger.warning("No chunks provided for relevance calculation")
            return 0.0
        
        try:
            valid_chunks = [chunk for chunk in retrieved_chunks if chunk.get("text", "").strip()]
            if not valid_chunks:
                logger.warning("No valid chunks with text content found")
                return 0.0
                
            openai.api_key = self.openai_api_key
            
            chunks_text = "\n\n".join([
                f"CHUNK {i+1}: {chunk.get('text', '')[:500]}" 
                for i, chunk in enumerate(valid_chunks[:3])
            ])
            
            relevance_prompt = f"""Analyze how well the provided context can answer the user's question.

USER QUESTION: "{user_message}"

AVAILABLE CONTEXT:
{chunks_text}

Rate the relevance on a scale of 0.0 to 1.0:
- 1.0: Context directly and completely answers the question
- 0.8-0.9: Context provides good answer with most details
- 0.6-0.7: Context partially answers or provides related information  
- 0.4-0.5: Context has some relevant information but incomplete
- 0.2-0.3: Context is tangentially related but not helpful
- 0.0-0.1: Context is completely irrelevant

Respond with ONLY the numeric score (e.g., 0.8):"""

            logger.info(f"Calculating relevance for query: '{user_message[:50]}...' with {len(valid_chunks)} chunks")
            
            response = openai.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": relevance_prompt}],
                max_tokens=20,
                temperature=0.1
            )
            
            response_content = response.choices[0].message.content.strip()
            logger.info(f"Raw relevance response: '{response_content}'")
            
            try:
                relevance_score = float(response_content)
            except ValueError:
                import re
                numbers = re.findall(r'\d+\.?\d*', response_content)
                if numbers:
                    relevance_score = float(numbers[0])
                    if relevance_score > 1.0:
                        relevance_score = relevance_score / 100.0
                else:
                    logger.warning(f"Could not parse relevance score from: '{response_content}'")
                    return 0.6
                    
            relevance_score = max(0.0, min(1.0, relevance_score))
            logger.info(f"Final relevance score: {relevance_score}")
            return relevance_score
                
        except Exception as e:
            logger.error(f"Relevance calculation failed: {str(e)}")
            import traceback
            logger.error(f"Relevance calculation full traceback: {traceback.format_exc()}")            
            return 0.6

def create_intelligent_rag_processor(openai_api_key: str, model: str = "gpt-4o-mini") -> IntelligentRAGProcessor:
    return IntelligentRAGProcessor(openai_api_key, model) 