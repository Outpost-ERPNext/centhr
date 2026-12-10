import { api, downloadFile } from "@/data/api"
import { METHOD } from "@/data/payrollDashboard"

/** The figures of a month, an employee, a department or the whole breakdown. */
export interface BreakdownFigures {
	ctc: number
	gross_pay: number
	deductions: number
	net_pay: number
}
export interface BreakdownEmployee extends BreakdownFigures {
	employee: string
	employee_name: string
	department: string
	currency: string
	/** By month key, "2026-07". */
	months: Record<string, BreakdownFigures>
}
export interface BreakdownDepartment extends BreakdownFigures {
	department: string
	employee_count: number
	employees: BreakdownEmployee[]
	months: Record<string, BreakdownFigures>
}
export interface SalaryBreakdown {
	from_date: string
	to_date: string
	currency: string | null
	months: { key: string; label: string }[]
	grand_totals: BreakdownFigures & { headcount: number; months: Record<string, BreakdownFigures> }
	department_groups: BreakdownDepartment[]
	employee_list: BreakdownEmployee[]
}
export type BreakdownGrouping = "dept_employee" | "department" | "employee"

export interface BreakdownFilters {
	company?: string
	from: string
	to: string
	/** Takes in the departments under it. */
	department?: string | null
	/** An employee ID or part of a name. */
	employee?: string
}

const breakdownArgs = (filters: BreakdownFilters) => ({
	from_date: filters.from,
	to_date: filters.to,
	company: filters.company || undefined,
	department: filters.department || undefined,
	employee: filters.employee?.trim() || undefined,
})

export const getSalaryBreakdown = (filters: BreakdownFilters) => api<SalaryBreakdown>(`${METHOD}.get_salary_breakdown`, breakdownArgs(filters))

/** The breakdown as an Excel salary register, rows grouped as the page shows them. */
export const exportSalaryBreakdown = (filters: BreakdownFilters, grouping: BreakdownGrouping) =>
	downloadFile(`${METHOD}.export_salary_breakdown`, { ...breakdownArgs(filters), grouping })

export const blankFigures = (): BreakdownFigures => ({ ctc: 0, gross_pay: 0, deductions: 0, net_pay: 0 })

/** Adds `source`'s figures, overall and month by month, to `target`. */
export function addFigures<T extends BreakdownFigures & { months: Record<string, BreakdownFigures> }>(target: T, source: BreakdownFigures & { months: Record<string, BreakdownFigures> }) {
	for (const key of ["ctc", "gross_pay", "deductions", "net_pay"] as const) {
		target[key] += source[key]
		for (const [month, figures] of Object.entries(source.months)) {
			target.months[month] ||= blankFigures()
			target.months[month][key] += figures[key]
		}
	}
	return target
}
