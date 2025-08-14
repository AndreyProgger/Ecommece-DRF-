from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from apps.profiles.models import ShippingAddress


class ProfilesViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_get_profile_view(self):
        url = "profiles/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK) or self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_post_profile_view(self):
        url = "profiles/"
        data = {"title": "New Book", "author": "New Author"}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Book.objects.count(), 3)
        new_book = Book.objects.get(title='New Book')
        self.assertEqual(new_book.author, 'New Author')

    def test_put_profile_view(self):
        url = "profiles/"
        data = {"title": "Updated Book", "author": "Updated Author"}
        response = self.client.put(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.book1.refresh_from_db()  # Обновляем book1 из БД
        self.assertEqual(self.book1.title, "Updated Book")
        self.assertEqual(self.book1.author, "Updated Author")

    def test_delete_profile_view(self):
        url = "profiles/"
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Book.objects.count(), 1)