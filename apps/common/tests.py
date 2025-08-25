from django.test import TestCase
from django.urls import reverse
from django.test import override_settings
import json


class HealthCheckTests(TestCase):
    
    def test_simple_health_check(self):
        response = self.client.get(reverse('common:simple_health_check'))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data['status'], 'OK')
    
    def test_basic_health_check(self):
        response = self.client.get(reverse('common:health_check'))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertIn('status', data)
        self.assertIn('timestamp', data)
        self.assertIn('services', data)
    
    def test_detailed_health_check(self):
        response = self.client.get(reverse('common:detailed_health_check'))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        
        self.assertIn('status', data)
        self.assertIn('timestamp', data)
        self.assertIn('application', data)
        self.assertIn('services', data)
        
        app_info = data['application']
        self.assertEqual(app_info['name'], 'Manta Engage')
        self.assertIn('version', app_info)
        self.assertIn('environment', app_info)
        
        services = data['services']
        self.assertIn('database', services)
        self.assertEqual(services['database']['status'], 'healthy')
    
    @override_settings(CACHES={})
    def test_health_check_without_cache(self):
        response = self.client.get(reverse('common:health_check'))
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.content)
        self.assertEqual(data['status'], 'healthy')
        self.assertNotIn('cache', data['services']) 