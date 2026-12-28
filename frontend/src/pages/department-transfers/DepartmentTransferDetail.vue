<template>
	<DocPageShell
		doctype="Department Transfer"
		list-label="Transfer"
		:page="page"
		:title="page.doc.value.employee_name || page.doc.value.employee || page.doc.value.name"
		:subtitle="page.isNew ? '' : transfer"
		:hidden-fields="['amended_from', 'naming_series']"
		:read-only-fields="page.doc.value.company ? [] : ['employee']"
		:link-filters="linkFilters"
		:link-queries="{ employee: 'erpnext.controllers.queries.employee_query' }"
		@change="onChange"
	>
		<template #actions>
			<DocActions :page="page" :allow-submit="!workflowActions.workflow.value">
				<WorkflowButtons :actions="workflowActions" />
			</DocActions>
		</template>
		<template #status>
			<span v-if="!page.isNew" class="flex items-center gap-2">
				<StatusBadge
					pill
					doctype="Department Transfer"
					:status="workflowActions.state.value || page.doc.value.status"
				/>
				<StatusBadge v-if="page.docstatus.value === 2" pill status="Cancelled" />
			</span>
		</template>
		<template #before-form>
			<p class="text-[13px] text-ch-ink-3">
				Choose a company, then one of its active employees. The head of the current department approves first, then
				the head of the new department. HR Manager approves for a department without a head. The second approval
				moves the employee to the new department, and gives them the new designation if one is set. Cancelling an
				approved transfer puts the old values back.
			</p>
		</template>
		<template v-if="!page.isNew && !page.editing.value" #aside>
			<SummaryCard
				title="Transfer"
				:items="[
					{ label: 'Employee', value: page.doc.value.employee, route: routeFor('Employee', page.doc.value.employee) },
					{ label: 'Company', value: page.doc.value.company },
					{ label: 'From', value: page.doc.value.old_department },
					{ label: 'To', value: page.doc.value.new_department },
					{ label: 'Current head', value: page.doc.value.old_department_head || 'None, HR Manager approves' },
					{ label: 'New head', value: page.doc.value.new_department_head || 'None, HR Manager approves' },
					{ label: 'From designation', value: page.doc.value.old_designation || '—' },
					{ label: 'To designation', value: page.doc.value.new_designation || 'No change' },
					{ label: 'Status', value: workflowActions.state.value || page.doc.value.status },
				]"
			/>
		</template>
	</DocPageShell>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { useRoute } from "vue-router"
import DocActions from "@/components/DocActions.vue"
import DocPageShell from "@/components/DocPageShell.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import SummaryCard from "@/components/SummaryCard.vue"
import WorkflowButtons from "@/components/WorkflowButtons.vue"
import { getList } from "@/data/list"
import { useDocPage } from "@/data/useDocPage"
import { useWorkflowActions } from "@/data/workflow"
import { routeFor } from "@/utils/routes"

const props = defineProps<{ name: string | null }>()
const route = useRoute()

const page = useDocPage("Department Transfer", props.name, {
	label: "Transfer",
	defaults: () => {
		const values: Record<string, any> = {}
		for (const key of ["company", "employee"]) if (route.query[key]) values[key] = route.query[key]
		return values
	},
	onLoaded: (doc) => {
		workflowActions.load(doc)
		if (!page.isNew) return
		if (doc.employee) setEmployee(doc.employee)
		else setDefaultCompany()
	},
})

const workflowActions = useWorkflowActions("Department Transfer", page)

const linkFilters = {
	// Company first: only its active employees and its departments
	employee: (doc: Record<string, any>) => ({ status: "Active", ...(doc.company ? { company: doc.company } : {}) }),
	new_department: (doc: Record<string, any>) => (doc.company ? { company: doc.company } : undefined),
}

const transfer = computed(() => {
	const d = page.doc.value
	const parts = []
	if (d.new_department) parts.push(`${d.old_department || "—"} → ${d.new_department}`)
	if (d.new_designation) parts.push(`${d.old_designation || "—"} → ${d.new_designation}`)
	else if (d.old_designation) parts.push(d.old_designation)
	return parts.join(" · ")
})

async function onChange(fieldname: string) {
	const d = page.doc.value
	if (fieldname === "company") {
		// The employee and departments may belong to the previous company
		d.employee = null
		d.employee_name = null
		d.old_department = null
		d.old_designation = null
		d.new_department = null
	}
	if (fieldname === "employee") await setEmployee(d.employee)
}

/** Shows the employee's name and current department before saving; the server sets them again on save. */
async function setEmployee(employee: string | null) {
	const d = page.doc.value
	const [row] = employee
		? await getList({
				doctype: "Employee",
				fields: ["employee_name", "department", "designation", "company"],
				filters: [["name", "=", employee]],
				limit: 1,
				silent: true,
			}).catch(() => [])
		: []
	d.employee_name = row?.employee_name || null
	d.old_department = row?.department || null
	d.old_designation = row?.designation || null
	if (row?.company && !d.company) d.company = row.company
}

/** Picks the company when the user can only see one. */
async function setDefaultCompany() {
	if (page.doc.value.company) return
	const companies = await getList({ doctype: "Company", fields: ["name"], limit: 2, silent: true }).catch(() => [])
	if (!page.doc.value.company && companies.length === 1) page.doc.value.company = companies[0].name
}
</script>
