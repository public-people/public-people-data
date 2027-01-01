import tempfile
from unittest.mock import Mock, patch

import requests
from django.conf import settings
from django.core.cache import cache
from django.test import TestCase, override_settings

from popolo.models import Membership, Organization, Person, Post

from publicpeople.news_api import NewsSearch


TEST_STATIC_ROOT = tempfile.mkdtemp(prefix='publicpeople-test-static-')

TEST_STORAGES = {
    **settings.STORAGES,
    'staticfiles': {
        'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage',
    },
}

TEST_PIPELINE = {
    **settings.PIPELINE,
    'PIPELINE_ENABLED': False,
    'PIPELINE_COLLECTOR_ENABLED': False,
}

TEST_CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'publicpeople-tests',
    }
}


@override_settings(
    STORAGES=TEST_STORAGES,
    PIPELINE=TEST_PIPELINE,
    STATIC_ROOT=TEST_STATIC_ROOT,
    CACHES=TEST_CACHES,
)
class PublicPeopleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.person = Person.objects.create(name='Test Person')
        self.organization = Organization.objects.create(name='Test Organization')
        self.post = Post.objects.create(
            label='Member',
            organization=self.organization,
        )
        self.membership = Membership.objects.create(
            person=self.person,
            organization=self.organization,
            post=self.post,
            role='Member',
            start_date='2020-01-01',
        )

    def tearDown(self):
        cache.clear()

    def test_home_page(self):
        response = self.client.get('/', {'q': 'Test Person'})

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Person')

    def test_static_pages(self):
        for url in ('/about', '/contact'):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)

    @patch('publicpeople.views.NewsSearch.search')
    def test_person_page(self, search):
        search.return_value = {
            'items': [],
            'next_before': None,
            'next_days': None,
            'days': 100,
            'error': False,
        }

        response = self.client.get(
            f'/person/{self.person.pk}-test-person')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Test Person')
        self.assertContains(response, 'Test Organization')
        self.assertNotContains(response, 'Page 1 of')
        search.assert_called_once_with('Test Person', before=None, days=None)

    @patch('publicpeople.views.NewsSearch.search')
    def test_person_page_uses_date_window_cursors(self, search):
        search.return_value = {
            'items': [],
            'next_before': '2026-12-01',
            'next_days': 50,
            'days': 50,
            'error': False,
        }

        response = self.client.get(
            f'/person/{self.person.pk}-test-person',
            {'before': '2026-12-02', 'days': '50'},
        )

        self.assertEqual(response.status_code, 200)
        search.assert_called_once_with(
            'Test Person', before='2026-12-02', days='50'
        )
        self.assertEqual(
            response.context['next_url'],
            f'/person/{self.person.pk}-test-person?before=2026-12-01&days=50',
        )
        self.assertEqual(
            response.context['prev_url'],
            f'/person/{self.person.pk}-test-person?days=50',
        )
        self.assertContains(response, 'Newest')
        self.assertContains(response, 'Older')
        self.assertNotContains(response, 'Page ')

    @patch('publicpeople.views.NewsSearch.search')
    def test_person_page_degrades_when_news_is_unavailable(self, search):
        search.return_value = {
            'items': [],
            'next_before': None,
            'next_days': None,
            'days': 100,
            'error': True,
        }

        response = self.client.get(f'/person/{self.person.pk}-test-person')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'News is temporarily unavailable')
        self.assertIn('private', response['Cache-Control'])
        self.assertIn('no-cache', response['Cache-Control'])

    def test_api(self):
        response = self.client.get('/api/persons/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)

        response = self.client.get('/api/memberships/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)

    def test_api_filtering(self):
        response = self.client.get('/api/persons/', {'name': 'Test Person'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 1)

        response = self.client.get('/api/persons/', {'name': 'Someone Else'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['count'], 0)

    def test_graphql(self):
        response = self.client.get(
            '/graphql',
            {'query': '{ person(id: %s) { name } }' % self.person.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()['data']['person']['name'],
            'Test Person',
        )

    def test_sitemap(self):
        response = self.client.get('/sitemap.xml')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f'/person/{self.person.pk}-test-person')


@override_settings(
    CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        }
    }
)
class NewsSearchTests(TestCase):
    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    @patch('publicpeople.news_api.requests.get')
    def test_search_uses_date_window_timeout_and_parses_next(self, get):
        response = Mock()
        response.json.return_value = {
            'results': [{'title': 'Article'}],
            'next': (
                'http://zanews:8000/api/articles/?'
                'basic_web_search=%22Test+Person%22&before=2026-12-01&days=100'
            ),
        }
        get.return_value = response

        result = NewsSearch.search('Test Person', days=500)

        self.assertEqual(result['items'], [{'title': 'Article'}])
        self.assertEqual(result['next_before'], '2026-12-01')
        self.assertEqual(result['next_days'], 100)
        self.assertEqual(result['days'], 100)
        self.assertFalse(result['error'])
        self.assertEqual(get.call_args.kwargs['params']['days'], 100)
        self.assertEqual(get.call_args.kwargs['timeout'], 10)
        response.raise_for_status.assert_called_once_with()

    @patch('publicpeople.news_api.requests.get')
    def test_successful_search_is_cached(self, get):
        response = Mock()
        response.json.return_value = {'results': [], 'next': None}
        get.return_value = response

        first = NewsSearch.search('Test Person')
        second = NewsSearch.search('Test Person')

        self.assertEqual(first, second)
        self.assertEqual(get.call_count, 1)

    @patch('publicpeople.news_api.requests.get')
    def test_failure_is_graceful_and_not_cached(self, get):
        get.side_effect = requests.Timeout('slow news API')

        first = NewsSearch.search('Test Person')
        second = NewsSearch.search('Test Person')

        self.assertTrue(first['error'])
        self.assertEqual(first['items'], [])
        self.assertIsNone(first['next_before'])
        self.assertTrue(second['error'])
        self.assertEqual(get.call_count, 2)
