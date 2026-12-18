import unittest
from fastapi.testclient import TestClient
from backend import app

class BackendTests(unittest.TestCase):
    def setUp(self): self.client = TestClient(app)
    def test_health(self): self.assertEqual(self.client.get('/health').json()['status'], 'ok')
    def test_schema_accepts_valid(self): self.assertEqual(self.client.post('/validate',json={'component':'text','text':'Hello'}).status_code,200)
    def test_schema_rejects_unsupported_component(self): self.assertEqual(self.client.post('/validate',json={'component':'shell','text':'Hello'}).status_code,422)
    def test_schema_rejects_extra(self): self.assertEqual(self.client.post('/validate',json={'component':'text','text':'Hello','command':'bad'}).status_code,422)
    def test_schema_rejects_malformed(self): self.assertEqual(self.client.post('/validate',content='{',headers={'content-type':'application/json'}).status_code,422)
    def test_stream_order(self): self.assertEqual(self.client.post('/stream',json={'provider':'mock','message':'test'}).text,'Mock response: test\nCompleted.')
    def test_provider_rejected(self): self.assertEqual(self.client.post('/stream',json={'provider':'cloud','message':'test'}).status_code,422)
    def test_mock_provider_error(self): self.assertEqual(self.client.post('/stream',json={'provider':'mock','message':'test','scenario':'error'}).status_code,502)
    def test_mock_provider_unavailable(self): self.assertEqual(self.client.post('/stream',json={'provider':'mock','message':'test','scenario':'unavailable'}).status_code,503)

if __name__ == '__main__': unittest.main()
