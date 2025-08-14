from django.urls import path

from apps.sellers.views import SellersView, SellerProductsView, SellerProductView, SellerOrdersView, SellerOrderItemsView
from apps.profiles.views import OrdersView, OrderItemsView

urlpatterns = [
    path("", SellersView.as_view()),
    path("products/", SellerProductsView.as_view()),
    path("products/<slug:slug>/", SellerProductView.as_view()),
    path("orders/", OrdersView.as_view()),
    path("orders/<str:tx_ref>/", OrderItemsView.as_view()),
    path("orders/", SellerOrdersView.as_view()),
    path("orders/<str:tx_ref>/", SellerOrderItemsView.as_view()),
]