import type { Column } from "@/components/DataTable.vue"
import { api, downloadFile } from "./api"
import { displayValue } from "@/utils/format"

const METHOD = "centhr.api.reports"
const NUMBERS = ["Currency", "Float", "Int", "Percent"]
const MIN_COLUMN_WIDTH = 110

/** The roles the server lets run the reports. */
export const REPORT_ROLES = ["HR Manager", "HR User"]

/** The reports, shown as cards on the Reports page. */
export const REPORT_PAGES = [
	{ label: "Employee Leave Balance", icon: "lucide-calendar-check", route: "/reports/employee-leave-balance", description: "Leave allocated, taken, expired and left, by employee" },
	{ label: "Salary Register", icon: "lucide-receipt", route: "/reports/salary-register", description: "Earnings, deductions and net pay of every salary slip" },
]

export type ReportFilters = Record<string, string | number>
export type ReportRow = Record<string, any>

export interface ReportColumn {
	fieldname: string
	label: string
	fieldtype?: string
	width?: number | string
}

export interface ReportResult {
	columns: ReportColumn[]
	rows: ReportRow[]
	/** The sums of the number columns, for a report that has them. */
	total: ReportRow | null
}

export const runReport = (report: string, filters: ReportFilters) =>
	api<ReportResult>(`${METHOD}.run_report`, { report, filters }, { silent: true })

export const exportReport = (report: string, filters: ReportFilters) => downloadFile(`${METHOD}.export_report`, { report, filters })

export const columnWidth = (column: ReportColumn) => Math.max(Number(column.width) || 0, MIN_COLUMN_WIDTH)

/** Table columns for a report's own columns. `mobile` are the ones a stacked mobile row shows. */
export function tableColumns(columns: ReportColumn[], currency: string | undefined, mobile: string[]): Column[] {
	return columns.map((column) => {
		const type = fieldtype(column)
		return {
			key: column.fieldname,
			label: column.label,
			width: `minmax(${columnWidth(column)}px, 1fr)`,
			sortable: true,
			align: NUMBERS.includes(type) ? "right" : "left",
			hideOnMobile: !mobile.includes(column.fieldname),
			format: (value) => displayValue(value, isDate(value) ? "Date" : type, currency),
		}
	})
}

/** HRMS writes some types in lower case, such as "float". */
function fieldtype(column: ReportColumn) {
	const type = column.fieldtype || "Data"
	return type.charAt(0).toUpperCase() + type.slice(1)
}

/** Salary Register gives its period as text columns. */
const isDate = (value: unknown) => typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value)
