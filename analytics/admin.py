from django.contrib import admin

from .models import ModelMetric, ModelRun, Post


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('record_id', 'salon_name', 'publish_date', 'platform', 'content_type',
                    'topic', 'paid_promotion', 'attributed_store_visits')
    list_filter = ('salon_name', 'platform', 'content_type', 'topic', 'paid_promotion')


class MetricInline(admin.TabularInline):
    model = ModelMetric
    extra = 0


@admin.register(ModelRun)
class ModelRunAdmin(admin.ModelAdmin):
    list_display = ('task', 'scenario', 'algo', 'is_best', 'created_at')
    list_filter = ('task', 'scenario', 'is_best')
    inlines = [MetricInline]
