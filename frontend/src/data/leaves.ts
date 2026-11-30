export interface LeavePage {
	label: string
	icon: string
	route: string
	doctype: string
	description: string
}

/** Leave masters and records, shown as cards on the Leaves page. */
export const LEAVE_PAGES: LeavePage[] = [
	{ label: "Leave Type", icon: "lucide-tags", route: "/leave-types", doctype: "Leave Type", description: "Kinds of leave and their rules" },
	{ label: "Leave Period", icon: "lucide-calendar-range", route: "/leave-periods", doctype: "Leave Period", description: "Leave years of each company" },
	{ label: "Leave Policy", icon: "lucide-scroll-text", route: "/leave-policies", doctype: "Leave Policy", description: "Annual allocation per leave type" },
	{
		label: "Leave Policy Assignment",
		icon: "lucide-user-check",
		route: "/leave-policy-assignments",
		doctype: "Leave Policy Assignment",
		description: "Which employee follows which leave policy",
	},
	{
		label: "Leave Allocation",
		icon: "lucide-calendar-plus",
		route: "/leave-allocations",
		doctype: "Leave Allocation",
		description: "Leave days given to each employee",
	},
	{
		label: "Leave Application",
		icon: "lucide-file-text",
		route: "/leave-applications",
		doctype: "Leave Application",
		description: "Leave requests and their approval",
	},
]

export const LEAVES_CRUMB = { label: "Leaves", route: "/leaves" }

export function isLeavePage(doctype: string) {
	return LEAVE_PAGES.some((p) => p.doctype === doctype)
}
