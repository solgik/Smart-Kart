import unittest
import test_mvp

class LocalAccountsTests(unittest.TestCase):
    setUp=test_mvp.MVPTests.setUp
    tearDown=test_mvp.MVPTests.tearDown
    def test_register_login_logout_keeps_accounts_isolated(self):
        self.phone.get('/')
        self.phone.post('/api/items',json={'name':'테스트 사용자'})
        credentials={'username':'shopper_one','password':'correct-horse-12'}
        response=self.phone.post('/api/account/register',json=credentials)
        self.assertEqual(response.status_code,200)
        self.assertNotIn('password',response.get_data(as_text=True))
        self.assertEqual(self.phone.get('/api/items').json['items'],[])
        self.phone.post('/api/items',json={'name':'사과'})
        self.assertEqual(self.other.post('/api/account/register',json=credentials).status_code,409)
        self.phone.post('/api/account/logout',json={})
        self.phone.get('/')
        self.assertEqual(self.phone.get('/api/items').json['items'],[])
        self.assertEqual(self.phone.post('/api/account/login',json={**credentials,'password':'bad-password'}).status_code,401)
        self.assertEqual(self.phone.post('/api/account/login',json=credentials).status_code,200)
        self.assertEqual(self.phone.get('/api/items').json['items'][0]['name'],'사과')

