from django.urls import path, include
from rest_framework.routers import DefaultRouter

# Users
from users.views import (
    SellerApplicationView,
    SellerApplicationViewSet,
    CustomerSignupView,
    UserProfileView,
    UserProfileUpdateView,
    CustomerListViewSet,
    VendorListViewSet,
    UserListView,
    UnifiedLoginView,
    ChangePasswordView,
    SetNewPasswordView,
    SendPasswordResetOTPView,
    VerifyPasswordResetOTPView,
    UserViewSet,
    AdminCreateVendorCreateView
    
)

# Products
from products.views import (
    ProductViewSet,
    ProductImageViewSet,
    ReturnProductViewSet,
    TopSellProductViewSet,
    PromotionViewSet,
    VendorProductList,
    DeliveredOrderItemViewSet,
    BulkProductsStatusUpdateViewSet,
    FeatureProductListView,
    FeatureProductCreateView,
    ProductsByCategoryView
)

# Common
from common.views import (
    CategoryViewSet,
    TagViewSet,
    SEOViewSet,
    SavedProductViewSet,
    OrderManagementViewSet,
    BannerViewSet,
    WishlistViewSet,)

# Dashboard
from dashboard.views import (
    VendorDashboardView,
    VendorSalesOverviewView,
    VendorPaymentsStatsView,
    VendorSalesPerformanceView,
    PayoutRequestViewSet,
    DashboardStatsView,
    LatestOrdersView, 
    LowStockAlertsView,
    VendorPerformanceViewSet,
    FurnitureSalesComparisonView,
    CategorySalesView,
    TopSellProductGraphView,
    TopSellCategoryVendorView
)

# Orders
from orders.views import (
    OrderViewSet,
    ShippingAddressViewSet,
    CartViewSet,
    OrderReceiptView,
    OrderItemViewSet,
    BulkOrdersStatusUpdateViewSet
)

# Payments
from payments.views import (
    StripeWebhookView,
    CheckoutViewSet,
)

# Terms
from terms.views import (
    AdminTermsViewSet,
    PrivacyPolicyView,
    TermsConditionView,
)

from review.views import ReviewViewSet


from common.views import ChildCategoryViewSet, PerentCategoryViewSet, SubCategoryViewSet, SubscibeUserViewSet


from flassdeals import views as flassdeals_views
from filtersbytype import views as filtersbytype_views
from products import views as product_views

from send_mail import views as send_mail_views



# -------- Router config --------
router = DefaultRouter()

# Common
router.register("categories", CategoryViewSet, basename="category")
router.register("tags", TagViewSet, basename="tag")
router.register("seo", SEOViewSet, basename="seo")
router.register("saved-products", SavedProductViewSet, basename="saved-product")
router.register("product-reviews", ReviewViewSet, basename="product-review")
router.register("admin/policies", AdminTermsViewSet, basename="admin-policies")
router.register("admin/banners", BannerViewSet, basename="banner")


router.register("send/mail", send_mail_views.EmailRecordViewSet, basename="email-record")



# Products
router.register("products", ProductViewSet, basename="product")
router.register("product-images", ProductImageViewSet, basename="product-image")
router.register("top/sell/products", TopSellProductViewSet, basename="top-sell-product")
router.register("promotions", PromotionViewSet, basename="promotion")
router.register("vendor/products", VendorProductList, basename="vendor-products")
router.register("returns/product", ReturnProductViewSet, basename="return-product")
router.register("deliverd/item", DeliveredOrderItemViewSet, basename="deliverd-product")



# Users
router.register("seller/applications", SellerApplicationViewSet, basename="seller-application")
router.register("customers", CustomerListViewSet, basename="customers")
router.register("vendors", VendorListViewSet, basename="vendors")
router.register("user-list", UserListView, basename="user")

router.register("users", UserViewSet, basename="user-viewset")



# Orders & Cart
router.register("orders", OrderViewSet, basename="order")
router.register("cart", CartViewSet, basename="cart")
router.register("vendor/order/list", OrderManagementViewSet, basename="order-manage")
router.register("order-items", OrderItemViewSet, basename="order-item")


router.register("checkout", CheckoutViewSet, basename="checkout")
router.register("payouts", PayoutRequestViewSet, basename="payout")
router.register('wishlist', WishlistViewSet, basename='wishlist')
router.register("admin/vendor-performance", VendorPerformanceViewSet, basename="vendor-performance")
router.register('shipping-addresses', ShippingAddressViewSet, basename='shipping-address')


router.register('bulk/products/status', BulkProductsStatusUpdateViewSet, basename='bulk-products-status')

router.register('bulk/orders/status', BulkOrdersStatusUpdateViewSet, basename='bulk-orders-status')


urlpatterns = [

    path("login/", UnifiedLoginView.as_view(), name="user-login"),
    path("signup/customer/", CustomerSignupView.as_view(), name="signup-customer"),
    path("seller/apply/", SellerApplicationView.as_view(), name="seller-application-create"),
    path("profile/", UserProfileView.as_view(), name="user-profile"),
    path("profile/update/", UserProfileUpdateView.as_view(), name="profile-update"),


    path('change-password/', ChangePasswordView.as_view(), name='change-password'),
    path('set-new-password/', SetNewPasswordView.as_view(), name='set-new-password'),
    path('send-reset-otp/', SendPasswordResetOTPView.as_view(), name='send-reset-otp'),
    path('verify-reset-otp/', VerifyPasswordResetOTPView.as_view(), name='verify-reset-otp'),


    path("receipt/<str:order_id>/", OrderReceiptView.as_view(), name="order-receipt"),

    # Vendor Dashboard
    path("vendor/dashboard/", VendorDashboardView.as_view(), name="vendor-dashboard"),
    path("vendor/sales-overview/", VendorSalesOverviewView.as_view(), name="vendor-sales-overview"),
    path("vendor/payments-stats/", VendorPaymentsStatsView.as_view(), name="vendor-payments-stats"),
    path("vendor/sales-performance/", VendorSalesPerformanceView.as_view(), name="vendor-sales-performance"),

    # Terms & Privacy
    path("terms/", TermsConditionView.as_view(), name="terms-condition"),
    path("privacy/", PrivacyPolicyView.as_view(), name="privacy-policy"),

    # Stripe webhook
    path("stripe/webhook/", StripeWebhookView.as_view(), name="stripe-webhook"),

    path("admin/stats/", DashboardStatsView.as_view(), name="dashboard-stats"),
    path("admin/top/sell/products/", TopSellProductGraphView.as_view(), name="sell-product-graph"),
    path("top-sell-products/", TopSellProductGraphView.as_view(), name="sell-product-graph"),
    path("admin/alerts/low-stock/", LowStockAlertsView.as_view(), name="low-stock-alerts"),
    #  http://10.10.13.16:2500/api/admin/sales-overview/?range=1y
    #  http://10.10.13.16:2500/api/admin/sales-overview/?range=30d
    #  http://10.10.13.16:2500/api/admin/sales-overview/?range=7d
    

    path("admin/latest-orders/", LatestOrdersView.as_view(), name="latest-orders"),
    path("admin/furniture-sales-comparison/", FurnitureSalesComparisonView.as_view(), name="furniture-sales-comparison"),
    path("admin/category-sales/", CategorySalesView.as_view(), name="category-sales"),
    path('top-sell-category-vendor/', TopSellCategoryVendorView.as_view(), name='top-sell-category-vendor'),


    # path("featured-products/",  featureproduct_views.FeatureProductListCreateView.as_view(), name="featured-product-list-create"),
    # path("featured-products/<int:pk>/", featureproduct_views.FeatureProductRetrieveUpdateDestroyView.as_view(), name="featured-product-rud"),
    # path("featured-products/product/<int:product_id>/", featureproduct_views.FeaturedProductsByProductView.as_view(), name="featured-products-by-product"),
    # path("featured-products/detail/<int:pk>/", featureproduct_views.FeaturedProductsRetrieveView.as_view(), name="featured-product-detail"),
    


    # FlassDeal URLs - cleaned up and standardized
    path("flash-deals/", flassdeals_views.FlassDealListCreateView.as_view(), name="flash-deal-create"),
    path("flash-deals/<int:pk>/", flassdeals_views.FlassDealRetrieveUpdateDestroyView.as_view(), name="flash-deal-detail"),
    path("flass-deals/product/list/", flassdeals_views.FlassDealsByProductView.as_view(), name="flass-deals-by-product"),


    path("featured-products/", FeatureProductListView.as_view(), name="featured-product-list"),
    path("featured-products/<int:pk>/", FeatureProductCreateView.as_view(), name="featured-product-update"),


    path("child-categories/", ChildCategoryViewSet.as_view(), name="child-category-list"),
    path("parent-categories/", PerentCategoryViewSet.as_view(), name="parent-category-list"),
    path("sub-categories/", SubCategoryViewSet.as_view(), name="sub-category-list"),

    path("products/by-category/<int:category_pk>/", ProductsByCategoryView.as_view(), name="products-by-category"),

    path("admin/vendor/create/", AdminCreateVendorCreateView.as_view(), name="vendor-admin-create"),


    path("filters-by-type/", filtersbytype_views.FilterByTypeListCreateView.as_view(), name="filterbytype-list-create"),
    path("filters-by-type/list/", filtersbytype_views.FilterByTypeListView.as_view(), name="filterbytype-list"),

    path("filter-options/", filtersbytype_views.FilterOptionListCreateView.as_view(), name="filteroption-list-create"),
    path("filter-options/list/", filtersbytype_views.FilterOptionListView.as_view(), name="filteroption-list"),
    path("filter-options/delete/<int:pk>/", filtersbytype_views.FilterOptionDeleteView.as_view(), name="filteroption-delete"),
    path("filter-by-type/<int:pk>/", filtersbytype_views.FilterByDeleteView.as_view(), name="filterbytype-delete"),

    path("products/filter/", product_views.ActiveProductListView.as_view(), name="filtered-products-list"),

    path("products/new-arrivals/", product_views.NewArrivalProductListView.as_view(), name="new-arrival-products-list"),

    path("filter-by-type/detail/<int:pk>/", filtersbytype_views.FilterByTypeRetrieveUpdateView.as_view(), name="filterbytype-rud"),
    path("filter-options/detail/<int:pk>/", filtersbytype_views.FilterOptionRetrieveUpdateView.as_view(), name="filteroption-rud"),

    path("subscibe-users/", SubscibeUserViewSet.as_view(), name="subscibe-user-list-create"),


    
    path("", include(router.urls)),
]
