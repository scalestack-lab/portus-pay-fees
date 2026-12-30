from portus_pay_fees import compare_fees, ls_days_remaining, recommend_rail

result = compare_fees(monthly_gmv_usd=10000, ticket_usd=50, intl_share=0.30, disputes_mo=2)
print(result["lowest_ongoing_cost"])
print(result["monthly_total_usd"])

rec = recommend_rail(
    monthly_gmv_usd=10000,
    seller_country="US",
    needs_mor_tax=True,
    is_migrating=True,
    has_paypal_subs=True,
)
print(rec["recommended_primary"], rec["warnings"])
print("Days until Lemon Squeezy shutdown:", ls_days_remaining())
