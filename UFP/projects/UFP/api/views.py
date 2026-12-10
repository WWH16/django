from datetime import datetime, timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from warehouse.models import FactFeedback

# 1st semester: Aug–Dec, 2nd semester: Jan–May
SEMESTER_MONTHS = {"1": (8, 12), "2": (1, 5)}


def _pct(n, d):
    return round(n / d * 100) if d else 0


def _in_semester(qs, semester):
    start, end = SEMESTER_MONTHS[semester]
    return qs.filter(timestamp__month__gte=start, timestamp__month__lte=end)


@staff_member_required
@require_GET
def osas_sentiment_dashboard(request):
    key = (request.GET.get("range") or "all").lower()
    def as_date(s):
        try:
            return datetime.strptime(s, "%Y-%m-%d").date()
        except Exception:
            return None

    start = as_date(request.GET.get("start"))
    end   = as_date(request.GET.get("end"))
    today = timezone.localdate()

    if not start and not end:
        if key == "7d": start, end = today - timedelta(days=6), today
        elif key == "30d": start, end = today - timedelta(days=29), today
        elif key == "this_month": start, end = today.replace(day=1), today
        elif key == "6m": start, end = today - timedelta(days=182), today
        elif key == "1y": start, end = today - timedelta(days=365), today
        else: start, end = None, None
    if start and not end: end = today
    if end and not start: start = today

    qs = FactFeedback.objects.select_related("service", "sentiment")
    if start and end:
        qs = qs.annotate(d=TruncDate("timestamp")).filter(d__gte=start, d__lte=end)

    total = qs.count()
    positive = qs.filter(sentiment__label='Positive').count()
    neutral  = qs.filter(sentiment__label='Neutral').count()
    negative = qs.filter(sentiment__label='Negative').count()

    per_service = (
        qs.values("service__service_name")
        .annotate(
            p=Count("pk", filter=Q(sentiment__label='Positive')),
            u=Count("pk", filter=Q(sentiment__label='Neutral')),
            n=Count("pk", filter=Q(sentiment__label='Negative')),
        )
        .order_by("service__service_name")
    )

    services = []
    for row in per_service:
        p, u, n = row["p"], row["u"], row["n"]
        services.append({
            "name": row["service__service_name"] or "Unknown",
            "positive": p,
            "neutral": u,
            "negative": n,
            "satisfaction": _pct(p, p + u + n),
            "percent_negative": _pct(n, p + u + n),
        })

    return JsonResponse({
        "range": key,
        "start": start.isoformat() if start else None,
        "end":   end.isoformat()   if end   else None,
        "total": total,
        "positive": positive,
        "neutral":  neutral,
        "negative": negative,
        "positive_percent": _pct(positive, total),
        "neutral_percent":  _pct(neutral, total),
        "negative_percent": _pct(negative, total),
        "services": services,
    })


@staff_member_required
@require_GET
def recent_osas_feedback(request):
    """
    Most recent OSAS feedback.
    Supports: ?limit=5&year=2024&semester=1&all_time=true
    """
    limit = int(request.GET.get('limit', 5))
    year = request.GET.get("year")
    semester = request.GET.get("semester")

    qs = FactFeedback.objects.select_related('service', 'sentiment')
    if request.GET.get("all_time", "false").lower() != "true" and year and year != 'all':
        try:
            qs = qs.filter(timestamp__year=int(year))
        except ValueError:
            pass
    if semester in SEMESTER_MONTHS:
        qs = _in_semester(qs, semester)

    return JsonResponse([
        {
            "service": (f.service and f.service.service_name) or "Unknown",
            "sentiment": (f.sentiment and f.sentiment.label) or "Unknown",
            "comments": f.comments or "",
        }
        for f in qs.order_by('-timestamp')[:max(1, min(limit, 20))]
    ], safe=False)


@staff_member_required
@require_GET
def service_feedback_by_semester(request):
    year = request.GET.get("year")
    all_time = request.GET.get("all_time", "false").lower() == "true"
    semester = request.GET.get("semester")

    feedbacks = FactFeedback.objects.select_related("service", "sentiment")

    if not all_time:
        if not year:
            return JsonResponse({"error": "Missing required parameter: year"}, status=400)
        try:
            year = int(year)
        except ValueError:
            return JsonResponse({"error": "Invalid year format"}, status=400)
        feedbacks = feedbacks.filter(timestamp__year=year)

    if semester in SEMESTER_MONTHS:
        feedbacks = _in_semester(feedbacks, semester)
    elif semester is not None:
        return JsonResponse({"error": "Invalid semester. Use ?semester=1|2."}, status=400)

    grouped = (
        feedbacks.values("service__service_name")
        .annotate(
            positive=Count("feedback_id", filter=Q(sentiment__label="Positive")),
            neutral=Count("feedback_id", filter=Q(sentiment__label="Neutral")),
            negative=Count("feedback_id", filter=Q(sentiment__label="Negative")),
            total=Count("feedback_id"),
        )
        .order_by("service__service_name")
    )

    results = [
        {
            "service": r["service__service_name"] or "Unknown Service",
            "positive": r["positive"],
            "neutral": r["neutral"],
            "negative": r["negative"],
            "total": r["total"],
            "positive_percent": _pct(r["positive"], r["total"]),
            "neutral_percent": _pct(r["neutral"], r["total"]),
            "negative_percent": _pct(r["negative"], r["total"]),
        }
        for r in grouped
    ]

    return JsonResponse({
        "year": year if not all_time else "all",
        "semester": semester,
        "program": None,
        "services": results
    })
