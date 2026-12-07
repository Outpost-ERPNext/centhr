"""Form Submission Status: every review asked for in a quarter, and the rating of each one given."""

import frappe

ALLOCATION = "PMS Form Allocation"
REVIEW = "PMS Question Form"


def get_review_status(filters: dict) -> list[dict]:
	"""The quarter's reviews the user may see, by department and reviewee. A company HR sees their own
	companies through their User Permissions; an HR without them sees every company."""
	rows = frappe.get_list(
		ALLOCATION,
		filters={**filters, "docstatus": 1},
		fields=[
			"name",
			"reviewee",
			"reviewee_name",
			"reviewer",
			"reviewer_name",
			"company",
			"department",
			"relationship_type",
			"status",
			"review_date",
		],
		order_by="department asc, reviewee_name asc, relationship_type asc, reviewer_name asc",
		limit=0,
	)
	given = get_given_reviews([row.name for row in rows])
	for row in rows:
		review = given.get(row.name)
		row.average_rating = review.average_rating if review else None
		row.rating_score = review.rating_score if review else None
	return rows


def get_given_reviews(allocations: list[str]) -> dict:
	"""The submitted review of each allocation. The user may see the allocations, so their ratings too."""
	if not allocations:
		return {}
	reviews = frappe.get_all(
		REVIEW,
		filters={"pms_form_allocation": ["in", allocations], "docstatus": 1},
		fields=["pms_form_allocation", "average_rating", "rating_score"],
	)
	return {review.pms_form_allocation: review for review in reviews}
