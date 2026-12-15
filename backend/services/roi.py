def calculate_roi(
    employees: int = 100,
    daily_interactions: int = 5000,
    aht_minutes: float = 6.0,
    working_days_per_month: int = 26,
    eligible_routine_pct: float = 70.0,
    routine_automation_pct: float = 85.0,
    hourly_agent_cost_usd: float = 6.5,
    api_cost_per_1k_interactions_usd: float = 1.8,
    monthly_server_cost_usd: float = 650.0,
    human_review_pct: float = 12.0,
    human_review_minutes: float = 1.5,
    monthly_maintenance_cost_usd: float = 900.0,
    usd_to_inr: float = 84.0,
) -> dict:
    """Compute hypothetical CX operational savings, AI TCO, net ROI, and 12-month projection."""
    eligible_daily = daily_interactions * (eligible_routine_pct / 100.0)
    automated_daily = round(eligible_daily * (routine_automation_pct / 100.0))
    automated_monthly = automated_daily * working_days_per_month
    total_monthly = daily_interactions * working_days_per_month

    gross_hours_saved_monthly = min(employees * working_days_per_month * 8, round((automated_monthly * aht_minutes) / 60.0, 2))
    review_interactions_monthly = round(automated_monthly * (human_review_pct / 100.0))
    review_hours_monthly = round((review_interactions_monthly * human_review_minutes) / 60.0, 2)
    net_hours_saved_monthly = round(max(0.0, gross_hours_saved_monthly - review_hours_monthly), 2)

    agent_hours_per_month = working_days_per_month * 8
    fte_equivalent_freed = round(net_hours_saved_monthly / max(agent_hours_per_month, 1), 1)

    gross_labor_savings_usd = round(gross_hours_saved_monthly * hourly_agent_cost_usd, 2)
    ai_api_cost_usd = round((total_monthly / 1000.0) * api_cost_per_1k_interactions_usd, 2)
    human_review_cost_usd = round(review_hours_monthly * hourly_agent_cost_usd, 2)
    total_ai_opex_usd = round(
        ai_api_cost_usd
        + monthly_server_cost_usd
        + human_review_cost_usd
        + monthly_maintenance_cost_usd,
        2,
    )
    net_monthly_savings_usd = round(gross_labor_savings_usd - total_ai_opex_usd, 2)
    roi_pct = round(100 * net_monthly_savings_usd / total_ai_opex_usd, 1) if total_ai_opex_usd else None
    payback_days = (
        round((total_ai_opex_usd / max(net_monthly_savings_usd / working_days_per_month, 0.01)), 1)
        if net_monthly_savings_usd > 0
        else None
    )

    projection = []
    cum_net = 0.0
    for m in range(1, 13):
        # Conservative ramp in months 1-2 (75%, 90%), full steady state months 3-12
        ramp = 0.75 if m == 1 else 0.90 if m == 2 else 1.0
        m_gross = round(gross_labor_savings_usd * ramp, 2)
        m_cost = round(total_ai_opex_usd, 2)
        m_net = round(m_gross - m_cost, 2)
        cum_net = round(cum_net + m_net, 2)
        projection.append(
            {
                "month": f"M{m}",
                "gross_savings_usd": m_gross,
                "total_cost_usd": m_cost,
                "net_savings_usd": m_net,
                "cumulative_net_usd": cum_net,
            }
        )

    annual_net_savings_usd = cum_net
    return {
        "disclaimer": "Hypothetical business simulation based on configurable operational assumptions; not audited Startek production financials.",
        "inputs": {
            "employees": employees,
            "usd_to_inr": usd_to_inr,
            "daily_interactions": daily_interactions,
            "aht_minutes": aht_minutes,
            "working_days_per_month": working_days_per_month,
            "eligible_routine_pct": eligible_routine_pct,
            "routine_automation_pct": routine_automation_pct,
            "hourly_agent_cost_usd": hourly_agent_cost_usd,
            "api_cost_per_1k_interactions_usd": api_cost_per_1k_interactions_usd,
            "monthly_server_cost_usd": monthly_server_cost_usd,
            "human_review_pct": human_review_pct,
            "human_review_minutes": human_review_minutes,
            "monthly_maintenance_cost_usd": monthly_maintenance_cost_usd,
        },
        "volume": {
            "total_monthly_interactions": total_monthly,
            "automated_daily_interactions": automated_daily,
            "automated_monthly_interactions": automated_monthly,
            "gross_hours_saved_monthly": gross_hours_saved_monthly,
            "review_hours_monthly": review_hours_monthly,
            "net_hours_saved_monthly": net_hours_saved_monthly,
            "fte_equivalent_freed": fte_equivalent_freed,
        },
        "financials": {
            "gross_labor_savings_usd": gross_labor_savings_usd,
            "ai_api_cost_usd": ai_api_cost_usd,
            "server_cost_usd": monthly_server_cost_usd,
            "human_review_cost_usd": human_review_cost_usd,
            "maintenance_cost_usd": monthly_maintenance_cost_usd,
            "total_ai_opex_usd": total_ai_opex_usd,
            "net_monthly_savings_usd": net_monthly_savings_usd,
            "net_monthly_savings_inr": round(net_monthly_savings_usd * usd_to_inr),
            "annual_net_savings_usd": annual_net_savings_usd,
            "roi_pct": roi_pct,
            "payback_days": payback_days,
        },
        "projection": projection,
    }
