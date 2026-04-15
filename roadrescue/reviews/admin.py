from django.contrib import admin
from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('driver', 'mechanic_profile', 'rating', 'created_at')
    list_filter = ('rating',)
    search_fields = ('driver__email', 'mechanic_profile__shop_name', 'comment')
    ordering = ('-created_at',)
