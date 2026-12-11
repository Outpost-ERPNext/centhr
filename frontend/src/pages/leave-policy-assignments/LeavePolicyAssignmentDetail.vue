<template>
	<DocPageShell
		doctype="Leave Policy Assignment"
		list-label="Leave Policy Assignment"
		:page="page"
		:title="page.doc.value.employee_name || page.doc.value.employee || page.doc.value.name"
		:subtitle="subtitle"
		:hidden-fields="hiddenFields"
		:read-only-fields="page.doc.value.company ? [] : ['employee']"
		:link-filters="linkFilters"
		:link-queries="{ employee: 'erpnext.controllers.queries.employee_query' }"
		@change="onChange"
	>
		<template #status>
			<StatusBadge v-if="!page.isNew" pill :status="docstatusLabel(page.docstatus.value)" />
		</template>
		<template v-if="page.editing.value" #before-form>
			<section v-if="companyEditable" class="rounded-5 border border-ch-line bg-ch-surface p-4 sm:p-5">
				<div class="grid grid-cols-1 gap-x-5 md:grid-cols-2">
					<LinkField
						:model-value="page.doc.value.company"
						doctype="Company"
						label="Company"
						required
						@update:model-value="setCompany"
					/>
				</div>
				<p class="mt-2 text-[12.5px] text-ch-ink-3">
					{{ page.doc.value.company ? "Only this company's active employees can be selected." : "Choose a company to pick an employee." }}
				</p>
			</section>
			<p class="text-[13px] text-ch-ink-3">
				Submitting the assignment allocates the policy's leave to the employee for the effective dates. Based on
				Leave Period or Joining Date fills the dates for you.
			</p>
		</template>
		<template v-if="!page.isNew && !page.editing.value" #aside>
			<SummaryCard
				title="Assignment"
				:items="[
					{ label: 'Employee', value: page.doc.value.employee, route: routeFor('Employee', page.doc.value.employee) },
					{ label: 'Company', value: page.doc.value.company },
					{ label: 'Leave policy', value: page.doc.value.leave_policy, route: routeFor('Leave Policy', page.doc.value.leave_policy) },
					{ label: 'Leave period', value: page.doc.value.leave_period, route: routeFor('Leave Period', page.doc.value.leave_period) },
					{ label: 'From', value: formatDate(page.doc.value.effective_from) },
					{ label: 'To', value: formatDate(page.doc.value.effective_to) },
					{
						label: 'Leave allocations',
						value: page.doc.value.leaves_allocated ? 'Created' : 'Not yet',
						route: page.doc.value.leaves_allocated
							? `/leave-allocations?employee=${encodeURIComponent(page.doc.value.employee)}`
							: null,
					},
				]"
			/>
		</template>
	</DocPageShell>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { useRoute } from "vue-router"
import DocPageShell from "@/components/DocPageShell.vue"
import LinkField from "@/components/fields/LinkField.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SummaryCard from "@/components/SummaryCard.vue"
import { getList } from "@/data/list"
import { useReadableFields } from "@/data/permissions"
import { useDocPage } from "@/data/useDocPage"
import { formatDate, formatDateShort, parseDate, toISODate } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import { docstatusLabel } from "@/utils/status"

const props = defineProps<{ name: string | null }>()
const route = useRoute()

const page = useDocPage("Leave Policy Assignment", props.name, {
	defaults: () => {
		const values: Record<string, any> = {}
		for (const key of ["company", "employee", "leave_policy"]) if (route.query[key]) values[key] = route.query[key]
		return values
	},
	onLoaded: (doc) => {
		if (!page.isNew) return
		if (doc.employee) setEmployee(doc.employee)
		else setDefaultCompany()
	},
})

/** Company comes first: it is fetched from the employee on save, so here it only scopes the employee picker. */
const companyEditable = computed(() => page.editing.value && (page.isNew || page.docstatus.value === 0))
const hiddenFields = computed(() => (companyEditable.value ? ["amended_from", "company"] : ["amended_from"]))

// As in the HRMS form: only submitted policies, and active leave periods of the employee's company
const leavePolicyFields = useReadableFields("Leave Policy")

const linkFilters = {
	employee: (doc: Record<string, any>) => ({ status: "Active", ...(doc.company ? { company: doc.company } : {}) }),
	// A policy with a company is only for that company's employees
	leave_policy: (doc: Record<string, any>) => ({
		docstatus: 1,
		...(doc.company && leavePolicyFields.readable("company") ? { company: ["in", [doc.company, ""]] } : {}),
	}),
	leave_period: (doc: Record<string, any>) => ({ is_active: 1, ...(doc.company ? { company: doc.company } : {}) }),
}

async function onChange(fieldname: string) {
	const d = page.doc.value
	if (fieldname === "employee") await setEmployee(d.employee)
	if (["employee", "assignment_based_on", "leave_period"].includes(fieldname)) await setEffectiveDates()
}

/** The company and name are fetched from the employee on save; the form needs the company now for the period picker. */
async function setEmployee(employee: string | null) {
	const d = page.doc.value
	const [row] = employee
		? await getList({
				doctype: "Employee",
				fields: ["employee_name", "company"],
				filters: [["name", "=", employee]],
				limit: 1,
				silent: true,
			}).catch(() => [])
		: []
	d.employee_name = row?.employee_name || null
	// Clearing the employee keeps the chosen company
	if (row?.company && d.company !== row.company) {
		d.company = row.company
		d.leave_period = null
	}
}

function setCompany(company: string | null) {
	const d = page.doc.value
	if (d.company === company) return
	d.company = company
	// The employee, policy and period may belong to the previous company
	d.employee = null
	d.employee_name = null
	d.leave_policy = null
	d.leave_period = null
}

/** Picks the company when the user can only see one. */
async function setDefaultCompany() {
	if (page.doc.value.company) return
	const companies = await getList({ doctype: "Company", fields: ["name"], limit: 2, silent: true }).catch(() => [])
	if (!page.doc.value.company && companies.length === 1) page.doc.value.company = companies[0].name
}

/** Fills the effective dates from the leave period, or one year from the joining date, as the HRMS form does. */
async function setEffectiveDates() {
	const d = page.doc.value
	if (!d.assignment_based_on) {
		d.effective_from = null
		d.effective_to = null
	} else if (d.assignment_based_on === "Leave Period" && d.leave_period) {
		const [period] = await getList({
			doctype: "Leave Period",
			fields: ["from_date", "to_date"],
			filters: [["name", "=", d.leave_period]],
			limit: 1,
			silent: true,
		}).catch(() => [])
		if (period) {
			d.effective_from = period.from_date
			d.effective_to = period.to_date
		}
	} else if (d.assignment_based_on === "Joining Date" && d.employee) {
		const [employee] = await getList({
			doctype: "Employee",
			fields: ["date_of_joining"],
			filters: [["name", "=", d.employee]],
			limit: 1,
			silent: true,
		}).catch(() => [])
		const joined = parseDate(employee?.date_of_joining)
		if (joined) {
			d.effective_from = employee.date_of_joining
			d.effective_to = toISODate(new Date(joined.getFullYear(), joined.getMonth() + 12, joined.getDate()))
		}
	}
}

const subtitle = computed(() => {
	const d = page.doc.value
	if (page.isNew || !d.leave_policy) return ""
	return `${d.leave_policy} · ${formatDateShort(d.effective_from)} – ${formatDateShort(d.effective_to)}`
})
</script>
