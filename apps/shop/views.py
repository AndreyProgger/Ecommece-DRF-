from drf_spectacular.utils import extend_schema
from rest_framework.decorators import permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db.models import Avg
from django.db import IntegrityError
from rest_framework import permissions

from apps.common.utils import set_dict_attr
from apps.shop.serializers import CategorySerializer, ProductSerializer, ReviewSerializer
from apps.shop.models import Category, Product, Review
from apps.sellers.models import Seller
from apps.shop.serializers import CheckoutSerializer, OrderSerializer
from apps.profiles.models import OrderItem, ShippingAddress, Order
from apps.shop.serializers import OrderItemSerializer, ToggleCartItemSerializer
from apps.common.permissions import IsAdmin
from apps.common.permissions import IsOwner
from rest_framework.throttling import UserRateThrottle, AnonRateThrottle
from rest_framework.throttling import ScopedRateThrottle
from apps.shop.filters import ProductFilter
from apps.shop.schema_examples import PRODUCT_PARAM_EXAMPLE


tags = ["Shop"]


class CategoriesView(APIView):
    serializer_class = CategorySerializer
    throttle_classes = [UserRateThrottle, AnonRateThrottle]

    @extend_schema(
        summary="Categories Fetch",
        description="""
            This endpoint returns all categories.
        """,
        tags=tags
    )
    def get(self, request, *args, **kwargs):
        categories = Category.objects.all()
        serializer = self.serializer_class(categories, many=True)
        return Response(data=serializer.data, status=200)

    @extend_schema(
        summary="Category Creating",
        description="""
            This endpoint creates categories.
        """,
        tags=tags
    )
    @permission_classes([IsAdmin])  # разрешение позволя
    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            new_cat = Category.objects.create(**serializer.validated_data)
            serializer = self.serializer_class(new_cat)
            return Response(serializer.data, status=201)
        else:
            return Response(serializer.errors, status=400)


class ProductsByCategoryView(APIView):
    """
        Этот код реализует простой эндпоинт для получения списка продуктов по slug категории.
        Он включает в себя обработку ошибок (если категория не найдена) и оптимизированный запрос к базе данных
    """
    serializer_class = ProductSerializer
    throttle_classes = [UserRateThrottle, AnonRateThrottle]

    @extend_schema(
        operation_id="category_products",
        summary="Category Products Fetch",
        description="""
            This endpoint returns all products in a particular category.
        """,
        tags=tags
    )
    def get(self, request, *args, **kwargs):
        category = Category.objects.get_or_none(slug=kwargs["slug"])
        if not category:
            return Response(data={"message": "Category does not exist!"}, status=404)
        products = Product.objects.select_related("category", "seller", "seller__user").filter(category=category)
        serializer = self.serializer_class(products, many=True)
        return Response(data=serializer.data, status=200)


class ProductsView(APIView):
    serializer_class = ProductSerializer

    @extend_schema(
        operation_id="all_products",
        summary="Product Fetch",
        description="""
            This endpoint returns all products.
        """,
        tags=tags,
        parameters=PRODUCT_PARAM_EXAMPLE,
    )
    def get(self, request, *args, **kwargs):
        products = Product.objects.select_related("category", "seller", "seller__user").annotate(avg_rating=Avg('review__rating')).all()
        filterset = ProductFilter(request.query_params, queryset=products)
        if filterset.is_valid():
            queryset = filterset.qs
            serializer = self.serializer_class(queryset, many=True)
            return Response(serializer.data)
        else:
            return Response(filterset.errors, status=400)


class ProductsBySellerView(APIView):
    serializer_class = ProductSerializer
    throttle_classes = [UserRateThrottle, AnonRateThrottle]

    @extend_schema(
        summary="Seller Products Fetch",
        description="""
            This endpoint returns all products in a particular seller.
        """,
        tags=tags
    )
    def get(self, request, *args, **kwargs):
        seller = Seller.objects.get_or_none(slug=kwargs["slug"])
        if not seller:
            return Response(data={"message": "Seller does not exist!"}, status=404)
        products = Product.objects.select_related("category", "seller", "seller__user").filter(seller=seller).annotate(avg_rating=Avg('review__rating'))
        serializer = self.serializer_class(products, many=True)
        return Response(data=serializer.data, status=200)


class ProductView(APIView):
    serializer_class = ProductSerializer
    throttle_classes = [UserRateThrottle, AnonRateThrottle]

    def get_object(self, slug):
        product = Product.objects.get_or_none(slug=slug).annotate(avg_rating=Avg('review__rating'))
        return product

    @extend_schema(
        operation_id="product_detail",
        summary="Product Details Fetch",
        description="""
            This endpoint returns the details for a product via the slug.
        """,
        tags=tags
    )
    def get(self, request, *args, **kwargs):
        product = self.get_object(kwargs['slug'])
        if not product:
            return Response(data={"message": "Product does not exist!"}, status=404)
        serializer = self.serializer_class(product)
        return Response(data=serializer.data, status=200)


class CartView(APIView):
    serializer_class = OrderItemSerializer
    permission_classes = [IsOwner]
    throttle_classes = [UserRateThrottle]

    @extend_schema(
        summary="Cart Items Fetch",
        description="""
            This endpoint returns all items in a user cart.
        """,
        tags=tags,
    )
    def get(self, request, *args, **kwargs):
        user = request.user
        orderitems = OrderItem.objects.filter(user=user, order=None).select_related(
            "product", "product__seller", "product__seller__user")
        serializer = self.serializer_class(orderitems, many=True)
        return Response(data=serializer.data)

    @extend_schema(
        summary="Toggle Item in cart",
        description="""
            This endpoint allows a user or guest to add/update/remove an item in cart.
            If quantity is 0, the item is removed from cart
        """,
        tags=tags,
        request=ToggleCartItemSerializer,
    )
    def post(self, request, *args, **kwargs):
        user = request.user
        serializer = ToggleCartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        quantity = data["quantity"]

        product = Product.objects.select_related("seller", "seller__user").get_or_none(slug=data["slug"])
        if not product:
            return Response({"message": "No Product with that slug"}, status=404)
        orderitem, created = OrderItem.objects.update_or_create(
            user=user,
            order=None,
            product=product,
            defaults={"quantity": quantity},
        )
        resp_message_substring = "Updated In"
        status_code = 200
        if created:
            status_code = 201
            resp_message_substring = "Added To"
        if orderitem.quantity == 0:
            resp_message_substring = "Removed From"
            orderitem.delete()
            data = None
        if resp_message_substring != "Removed From":
            serializer = self.serializer_class(orderitem)
            data = serializer.data
        return Response(data={"message": f"Item {resp_message_substring} Cart", "item": data}, status=status_code)


class CheckoutView(APIView):
    serializer_class = CheckoutSerializer
    permission_classes = [IsOwner]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = 'post_scope'

    @extend_schema(
        summary="Checkout",
        description="""
               This endpoint allows a user to create an order through which payment can then be made through.
               """,
        tags=tags,
        request=CheckoutSerializer,
    )
    def post(self, request, *args, **kwargs):
        # Proceed to checkout
        user = request.user
        orderitems = OrderItem.objects.filter(user=user, order=None)
        if not orderitems.exists():
            return Response({"message": "No Items in Cart"}, status=404)

        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        shipping_id = data.get("shipping_id")
        if shipping_id:
            # Получаем информацию о доставке на основе идентификатора доставки, введенного пользователем.
            shipping = ShippingAddress.objects.get_or_none(id=shipping_id)
            if not shipping:
                return Response({"message": "No shipping address with that ID"}, status=404)

        fields_to_update = [
            "full_name",
            "email",
            "phone",
            "address",
            "city",
            "country",
            "zipcode",
        ]
        data = {}
        for field in fields_to_update:
            value = getattr(shipping, field)
            data[field] = value

        order = Order.objects.create(user=user, **data)
        orderitems.update(order=order)

        serializer = OrderSerializer(order)
        return Response(data={"message": "Checkout Successful", "item": serializer.data}, status=200)


class RatingView(APIView):
    serializer_class = ReviewSerializer
    throttle_classes = [UserRateThrottle, AnonRateThrottle]

    def get_object(self, slug):
        product = Product.objects.get_or_none(slug=slug)
        return product

    @extend_schema(
        summary="Rating Fetch",
        description="""
                This endpoint returns all items in ratings of a product.
            """,
        tags=tags,
    )
    def get(self, request, *args, **kwargs):
        product = self.get_object(kwargs['slug'])
        if not product:
            return Response(data={"message": "Product does not exist!"}, status=404)
        reviews = Review.objects.filter(product=product).select_related(
            "product", "user")
        serializer = self.serializer_class(reviews, many=True)
        return Response(data=serializer.data, status=200)

    @extend_schema(
        summary="Product Rating Create",
        description="""
                        This endpoint create a rating of product.
                    """,
        tags=tags
    )
    @permission_classes(permissions.IsAuthenticated)
    def post(self, request, *args, **kwargs):
        product = self.get_object(kwargs['slug'])
        if not product:
            return Response(data={"message": "Product does not exist!"}, status=404)

        serializer = self.serializer_class(data=request.data)
        if serializer.is_valid():
            validated = serializer.validated_data
            try:
                new_rate = Review.objects.create(
                    user=request.user,
                    product=product,
                    rating=validated.get("rating"),
                    text=validated.get("text", "")
                )
                out_serializer = self.serializer_class(new_rate)
                return Response(out_serializer.data, status=201)
            except IntegrityError:
                return Response(serializer.errors, status=403)

        else:
            return Response(serializer.errors, status=400)

    @extend_schema(
        summary="Product Rating Delete",
        description="""
                        This endpoint deletes a rating of product.
                    """,
        tags=tags
    )
    @permission_classes(permissions.IsAuthenticated)
    def delete(self, request, *args, **kwargs):
        product = self.get_object(kwargs['slug'])
        if not product:
            return Response(data={"message": "Product does not exists!"}, status=404)
        rate_to_delete = Review.objects.get(product=product, user=request.user)
        if bool(rate_to_delete):
            return Response(data={"message": "Review not found"}, status=404)
        rate_to_delete.delete()
        return Response(data={"message": "Review deleted successfully"}, status=200)

    @extend_schema(
        summary="Product Rating Update",
        description="""
                    This endpoint updates a rating of product.
                """,
        tags=tags
    )
    @permission_classes(permissions.IsAuthenticated)
    def put(self, request, *args, **kwargs):
        product = self.get_object(kwargs['slug'])
        if not product:
            return Response(data={"message": "Product does not exist!"}, status=404)
        serializer = self.serializer_class(data=request.data)
        review = Review.objects.filter(product=product, user=request.user)
        if bool(review):
            if serializer.is_valid():
                data = serializer.validated_data
                rating = data.pop("rating", None)
                text = data.pop("rating", None)
                update_rate = Review.objects.update(
                    user=request.user,
                    product=product,
                    rating=rating,
                    text=text
                )
                update_rate.save()
                serializer = ReviewSerializer(update_rate)
                return Response(data=serializer.data, status=200)
            else:
                return Response(data=serializer.errors, status=400)
        else:
            return Response(data={"message": "Review not found"}, status=404)