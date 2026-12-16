from django.db import models


class Post(models.Model):
    """一則社群貼文紀錄（對應 xlsx synthetic_data 一列）。"""
    record_id = models.CharField(max_length=20, primary_key=True)
    salon_id = models.CharField(max_length=10, db_index=True)
    salon_name = models.CharField(max_length=30)
    publish_date = models.DateField(db_index=True)
    weekday = models.CharField(max_length=5)
    is_weekend = models.BooleanField()
    platform = models.CharField(max_length=20, db_index=True)
    content_type = models.CharField(max_length=20)
    topic = models.CharField(max_length=20)
    cta_type = models.CharField(max_length=20)
    posting_hour = models.IntegerField()
    video_length_sec = models.IntegerField()
    paid_promotion = models.BooleanField()
    discount_pct = models.IntegerField()
    reach = models.IntegerField()
    video_views = models.IntegerField()
    engagement = models.IntegerField()
    profile_visits = models.IntegerField()
    booking_link_clicks = models.IntegerField()
    booking_inquiries = models.IntegerField()
    bookings = models.IntegerField()
    attributed_store_visits = models.IntegerField()
    conversion_rate_click_to_visit = models.FloatField()
    avg_revenue_per_visit_ntd = models.IntegerField()
    estimated_attributed_revenue_ntd = models.IntegerField()

    class Meta:
        ordering = ['publish_date', 'record_id']

    def __str__(self):
        return f'{self.record_id} {self.salon_name} {self.platform}'


class ModelRun(models.Model):
    SCENARIOS = [('pre', '發布前'), ('post', '發布後')]
    TASKS = [('clf', '分類'), ('reg', '迴歸')]
    created_at = models.DateTimeField(auto_now_add=True)
    scenario = models.CharField(max_length=4, choices=SCENARIOS)
    task = models.CharField(max_length=3, choices=TASKS)
    algo = models.CharField(max_length=20)
    params = models.JSONField(default=dict)
    train_range = models.CharField(max_length=40)
    test_range = models.CharField(max_length=40)
    artifact_path = models.CharField(max_length=200)
    is_best = models.BooleanField(default=False)

    class Meta:
        ordering = ['task', 'scenario', 'algo']

    def __str__(self):
        return f'{self.task}/{self.scenario}/{self.algo}'


class ModelMetric(models.Model):
    run = models.ForeignKey(ModelRun, on_delete=models.CASCADE, related_name='metrics')
    split = models.CharField(max_length=4)  # cv / test
    name = models.CharField(max_length=30)
    value = models.FloatField()
    std = models.FloatField(null=True, blank=True)
