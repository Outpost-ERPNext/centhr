/** The deadline rules of a statutory obligation, shared by its form and the list of obligations. */
export const NO_DEADLINE = "No deadline"
export const WORKING_DAYS = "Working days after cycle end"
export const FREQUENCIES = ["Monthly", "Quarterly", "Bi-Annually", "Yearly", NO_DEADLINE]
export const DUE_RULES = [
	{ label: "Day of the next month", value: "Day of month" },
	{ label: "Working days after the cycle ends", value: WORKING_DAYS },
]
