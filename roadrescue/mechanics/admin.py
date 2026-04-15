from django.contrib import admin
from .models import MechanicProfile, Service, MechanicDocument


class ServiceInline(admin.TabularInline):
    model = Service
    extra = 0


class DocumentInline(admin.TabularInline):
    model = MechanicDocument
    extra = 0


@admin.register(MechanicProfile)
class MechanicProfileAdmin(admin.ModelAdmin):
    list_display = ('shop_name', 'user', 'city', 'approval_status', 'is_currently_available', 'avg_rating', 'total_jobs')
    list_filter = ('approval_status', 'is_currently_available', 'is_mobile_mechanic', 'is_highway_support')
    search_fields = ('shop_name', 'city', 'user__email')
    inlines = [ServiceInline, DocumentInline]
    actions = ['approve_mechanics', 'reject_mechanics']

    def approve_mechanics(self, request, queryset):
        queryset.update(approval_status='APPROVED')
    approve_mechanics.short_description = 'Approve selected mechanics'

    def reject_mechanics(self, request, queryset):
        queryset.update(approval_status='REJECTED')
    reject_mechanics.short_description = 'Reject selected mechanics'


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ('name', 'mechanic', 'price', 'is_emergency')
    list_filter = ('is_emergency',)


@admin.register(MechanicDocument)
class MechanicDocumentAdmin(admin.ModelAdmin):
    list_display = ('mechanic', 'doc_type', 'is_verified', 'uploaded_at')
    list_filter = ('doc_type', 'is_verified')
