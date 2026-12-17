"""Form Submission Status: every review asked for in a quarter, and the rating of each one given."""

import frappe

from centhr.pms.scoring import review_score

ALLOCATION = "PMS Form Allocation"
REVIEW = "PMS Question Form"


def get_review_status(filters: dict) -> list[dict]:
	"""The quarter's reviews the user may see, by department and reviewee. HR sees their
	own companies, see company_access."""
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
	designations = get_designations({row.reviewee for row in rows})
	scores = get_scores(rows, given)
	for row in rows:
		review = given.get(row.name)
		row.average_rating = review.average_rating if review else None
		row.rating_score = review.rating_score if review else None
		row.designation = designations.get(row.reviewee)
		row.reviewee_score = scores.get(row.reviewee)
	return rows


def get_scores(rows: list, given: dict) -> dict[str, float | None]:
	"""Employee -> their 360 score so far, from the reviews listed only: a user who may see some of an
	employee's reviews does not learn the score of the others."""
	reviews = {}
	for row in rows:
		review = given.get(row.name)
		if review:
			weight = review.peers_weight if row.relationship_type == "Peers" else review.superior_weight
			reviews.setdefault(row.reviewee, []).append((review.rating_score, weight))
	return {employee: review_score(scores) for employee, scores in reviews.items()}


def get_designations(employees: set[str]) -> dict[str, str]:
	rows = frappe.get_all("Employee", filters={"name": ["in", list(employees) or [""]]}, fields=["name", "designation"])
	return {row.name: row.designation for row in rows}


def get_given_reviews(allocations: list[str]) -> dict:
	"""The submitted review of each allocation. The user may see the allocations, so their ratings too."""
	if not allocations:
		return {}
	reviews = frappe.get_all(
		REVIEW,
		filters={"pms_form_allocation": ["in", allocations], "docstatus": 1},
		fields=["pms_form_allocation", "average_rating", "rating_score", "superior_weight", "peers_weight"],
	)
	return {review.pms_form_allocation: review for review in reviews}
