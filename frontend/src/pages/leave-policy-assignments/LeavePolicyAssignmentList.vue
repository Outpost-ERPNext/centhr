<template>
	<PageHeader :crumbs="[LEAVES_CRUMB, { label: 'Leave Policy Assignment' }]">
		<template #actions>
			<Button
				v-if="can('Leave Policy Assignment').create"
				variant="solid"
				icon-left="lucide-plus"
				label="New assignment"
				:route="{ name: 'LeavePolicyAssignmentNew', query: newQuery }"
			/>
		</template>
	</PageHeader>

	<FilterBar
		v-model:search="list.state.search"
		:total="list.total.value"
		:active="hasFilters"
		search-placeholder="Search employee or ID"
		noun="assignment"
		@clear="list.clearFilters"
	>
		<FilterLink v-model="list.state.filters.employee" doctype="Employee" placeholder="Employee" />
		<FilterLink v-model="list.state.filters.leave_policy" doctype="Leave Policy" placeholder="Leave policy" />
		<FilterLink v-model="list.state.filters.company" doctype="Company" placeholder="Company" />
		<FilterSelect
			v-model="list.state.filters.state"
			:options="[
				{ label: 'Draft', value: '0' },
				{ label: 'Submitted', value: '1' },
				{ label: 'Cancelled', value: '2' },
			]"
			placeholder="Status"
		/>
	</FilterBar>

	<DataTable
		:columns="columns"
		:rows="list.rows.value"
		:loading="list.loading.value"
		:error="list.error.value"
		:sort-field="list.state.sortField"
		:sort-order="list.state.sortOrder"
		:show-clear="hasFilters"
		empty-icon="lucide-user-check"
		empty-message="No leave policy assignments match these filters"
		mobile-aside="docstatus"
		min-width="820px"
		@sort="list.toggleSort"
		@row-click="(row) => router.push(`/leave-policy-assignments/${encodeURIComponent(row.name)}`)"
		@clear-filters="list.clearFilters"
	>
		<template #cell-employee_name="{ row }">
			<div class="min-w-0">
				<div class="truncate font-medium text-ch-ink">{{ row.employee_name || row.employee }}</div>
				<div class="truncate text-[12px] text-ch-ink-3">{{ row.employee }} · {{ row.name }}</div>
			</div>
		</template>
		<template #cell-docstatus="{ row }">
			<StatusBadge :status="docstatusLabel(row.docstatus)" />
		</template>
	</DataTable>

	<Pager v-model:page="list.state.page" v-model:page-size="list.state.pageSize" :total="list.total.value" />
</template>

<script setup lang="ts">
import { computed } from "vue"
import { useRouter } from "vue-router"
import { Button } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import DataTable, { type Column } from "@/components/DataTable.vue"
import Pager from "@/components/Pager.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { useDocList, type Filter } from "@/data/list"
import { LEAVES_CRUMB } from "@/data/leaves"
import { can } from "@/data/permissions"
import { formatDateShort } from "@/utils/format"
import { docstatusLabel } from "@/utils/status"

const router = useRouter()

const list = useDocList({
	doctype: "Leave Policy Assignment",
	fields: [
		"name",
		"employee",
		"employee_name",
		"leave_policy",
		"company",
		"assignment_based_on",
		"effective_from",
		"effective_to",
		"leaves_allocated",
		"docstatus",
	],
	searchFields: ["employee_name", "employee", "name"],
	defaultSort: { field: "effective_from", order: "desc" },
	buildFilters: (state) => {
		const filters: Filter[] = []
		for (const key of ["employee", "leave_policy", "leave_period", "company"]) {
			if (state.filters[key]) filters.push([key, "=", state.filters[key]])
		}
		if (state.filters.state) filters.push(["docstatus", "=", Number(state.filters.state)])
		return filters
	},
})

/** Carries the employee and policy filters into a new assignment. */
const newQuery = computed(() => {
	const query: Record<string, string> = {}
	for (const key of ["employee", "leave_policy"]) if (list.state.filters[key]) query[key] = String(list.state.filters[key])
	return query
})
const hasFilters = computed(() => !!list.state.search || Object.values(list.state.filters).some(Boolean))

const columns: Column[] = [
	{ key: "employee_name", label: "Employee", width: "minmax(200px,2fr)", sortable: true },
	{ key: "leave_policy", label: "Leave policy", width: "minmax(130px,1.4fr)", sortable: true },
	{ key: "company", label: "Company", width: "minmax(110px,1.2fr)", sortable: true },
	{
		key: "effective_from",
		label: "Effective",
		width: "minmax(170px,1.6fr)",
		sortable: true,
		format: (_, row) => `${formatDateShort(row.effective_from)} – ${formatDateShort(row.effective_to)}`,
	},
	{
		key: "leaves_allocated",
		label: "Allocated",
		width: "minmax(80px,0.8fr)",
		align: "right",
		format: (v) => (v ? "Yes" : "No"),
	},
	{ key: "docstatus", label: "Status", width: "minmax(90px,1fr)", sortable: true },
]
</script>
