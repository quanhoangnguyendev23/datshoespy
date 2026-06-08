from django.shortcuts import render
from django.contrib.admin.views.decorators import staff_member_required
from django.utils import timezone
from django.db.models import Sum, Count, Avg, F
from django.db.models.functions import TruncDay
from datetime import timedelta
import json

from apps.cart.models import Order, OrderItem


def fmt(value):
    """Format số tiền kiểu Việt Nam: 1.500.000"""
    try:
        return '{:,.0f}'.format(float(value)).replace(',', '.')
    except (TypeError, ValueError):
        return '0'


@staff_member_required
def dashboard_stats(request):
    today = timezone.localdate()
    period = request.GET.get('period', '30d')
    days_map = {'7d': 7, '30d': 30, '90d': 90, '1y': 365}
    days = days_map.get(period, 30)
    start_date = today - timedelta(days=days)

    SUCCESS_STATUSES = ['paid', 'confirmed']
    base_qs = Order.objects.filter(created_at__date__gte=start_date)
    done_qs = base_qs.filter(status__in=SUCCESS_STATUSES)

    total_revenue   = done_qs.aggregate(t=Sum('total_amount'))['t'] or 0
    total_orders    = base_qs.count()
    done_orders     = done_qs.count()
    avg_order_value = done_qs.aggregate(a=Avg('total_amount'))['a'] or 0
    total_customers = done_qs.values('user').distinct().count()
    total_discount  = done_qs.aggregate(d=Sum('discount_amount'))['d'] or 0

    prev_start   = start_date - timedelta(days=days)
    prev_revenue = (
        Order.objects.filter(
            created_at__date__gte=prev_start,
            created_at__date__lt=start_date,
            status__in=SUCCESS_STATUSES,
        ).aggregate(t=Sum('total_amount'))['t'] or 0
    )
    revenue_growth = round((float(total_revenue) - float(prev_revenue)) / float(prev_revenue) * 100, 1) if prev_revenue else 0

    daily = (
        done_qs.annotate(day=TruncDay('created_at'))
        .values('day').annotate(revenue=Sum('total_amount'), cnt=Count('id')).order_by('day')
    )
    chart_labels  = [r['day'].strftime('%d/%m') for r in daily]
    chart_revenue = [float(r['revenue']) for r in daily]
    chart_orders  = [r['cnt'] for r in daily]

    STATUS_VI = {
        'pending': 'Chờ thanh toán', 'confirmed': 'Đã xác nhận (COD)',
        'paid': 'Đã thanh toán', 'failed': 'Thanh toán thất bại', 'cancelled': 'Đã hủy',
    }
    status_raw    = base_qs.values('status').annotate(cnt=Count('id')).order_by('-cnt')
    status_labels = [STATUS_VI.get(r['status'], r['status']) for r in status_raw]
    status_counts = [r['cnt'] for r in status_raw]

    PAYMENT_VI = {'momo': 'MoMo', 'sepay': 'SePay', 'cod': 'COD'}
    payment_raw    = done_qs.values('payment_method').annotate(cnt=Count('id')).order_by('-cnt')
    payment_labels = [PAYMENT_VI.get(r['payment_method'], r['payment_method']) for r in payment_raw]
    payment_counts = [r['cnt'] for r in payment_raw]

    top_products_qs = list(
        OrderItem.objects.filter(order__in=done_qs)
        .values('product_name')
        .annotate(total_qty=Sum('quantity'), total_rev=Sum(F('quantity') * F('price')))
        .order_by('-total_qty')[:10]
    )
    # Thêm trường đã format vào mỗi item
    for p in top_products_qs:
        p['total_rev_fmt'] = fmt(p['total_rev'])
    max_qty = top_products_qs[0]['total_qty'] if top_products_qs else 1

    # Thêm trường fmt vào recent_orders
    recent_orders_qs = list(base_qs.order_by('-created_at')[:10].values(
        'code', 'full_name', 'user__username', 'created_at',
        'total_amount', 'status', 'payment_method'
    ))
    for o in recent_orders_qs:
        o['total_amount_fmt'] = fmt(o['total_amount'])
        o['full_name'] = o['full_name'] or o['user__username'] or ''

    context = {
        'period': period, 'start_date': start_date, 'today': today,
        'total_revenue_fmt':   fmt(total_revenue),
        'avg_order_value_fmt': fmt(avg_order_value),
        'total_discount_fmt':  fmt(total_discount),
        'total_orders':    total_orders,
        'done_orders':     done_orders,
        'total_customers': total_customers,
        'revenue_growth':  revenue_growth,
        'chart_labels':    json.dumps(chart_labels),
        'chart_revenue':   json.dumps(chart_revenue),
        'chart_orders':    json.dumps(chart_orders),
        'status_labels':   json.dumps(status_labels),
        'status_counts':   json.dumps(status_counts),
        'payment_labels':  json.dumps(payment_labels),
        'payment_counts':  json.dumps(payment_counts),
        'top_products':    top_products_qs,
        'max_qty':         max_qty,
        'recent_orders':   recent_orders_qs,
    }
    return render(request, 'dashboard/stats.html', context)