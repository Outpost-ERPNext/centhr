<template>
	<PageHeader :crumbs="[{ label: 'Employees', route: '/employees' }, { label: 'Transfer' }]">
		<template #actions>
			<Button
				v-if="can('Department Transfer').create"
				variant="solid"
				icon-left="lucide-plus"
				label="New transfer"
				:route="{ name: 'DepartmentTransferNew', query: newQuery }"
			/>
		</template>
	</PageHeader>

	<FilterBar
		v-model:search="list.state.search"
		:total="list.total.value"
		:active="hasFilters"
		search-placeholder="Search employee or ID"
		noun="transfer"
		@clear="list.clearFilters"
	>
		<FilterLink
			v-model="list.state.filters.employee"
			doctype="Employee"
			placeholder="Employee"
			:filters="list.state.filters.company ? { company: list.state.filters.company } : undefined"
		/>
		<FilterLink v-model="list.state.filters.company" doctype="Company" placeholder="Company" />
		<FilterLink v-model="list.state.filters.new_department" doctype="Department" placeholder="New department" />
		<FilterSelect
			v-model="list.state.filters.status"
			:options="['Pending', 'Approved', 'Rejected']"
			placeholder="Status"
		/>
		<FilterSelect
			v-model="list.state.filters.state"
			:options="[
				{ label: 'Draft', value: '0' },
				{ label: 'Submitted', value: '1' },
				{ label: 'Cancelled', value: '2' },
			]"
			placeholder="Document"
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
		empty-icon="lucide-arrow-left-right"
		:empty-message="hasFilters ? 'No transfers match these filters' : 'No transfers yet'"
		mobile-aside="status"
		min-width="860px"
		@sort="list.toggleSort"
		@row-click="(row) => router.push(`/department-transfers/${encodeURIComponent(row.name)}`)"
		@clear-filters="list.clearFilters"
	>
		<template #cell-employee_name="{ row }">
			<div class="min-w-0">
				<div class="truncate font-medium text-ch-ink">{{ row.employee_name || row.employee }}</div>
				<div class="truncate text-[12px] text-ch-ink-3">{{ row.employee }} · {{ row.name }}</div>
			</div>
		</template>
		<template #cell-new_department="{ row }">
			<div class="min-w-0">
				<div class="truncate">
					<span class="text-ch-ink-3">{{ row.old_department || "—" }}</span>
					<span class="mx-1 text-ch-ink-3">→</span>
					<span class="text-ch-ink">{{ row.new_department }}</span>
				</div>
				<div v-if="row.new_designation" class="truncate text-[12px] text-ch-ink-3">
					{{ row.old_designation || "—" }} → {{ row.new_designation }}
				</div>
				<div v-else-if="row.old_designation" class="truncate text-[12px] text-ch-ink-3">
					{{ row.old_designation }}
				</div>
			</div>
		</template>
		<template #cell-status="{ row }">
			<StatusBadge
				doctype="Department Transfer"
				:status="row.docstatus === 2 ? 'Cancelled' : row.workflow_state || row.status"
			/>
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
import { loadMeta } from "@/data/meta"
import { can } from "@/data/permissions"
import { formatDateShort } from "@/utils/format"

const router = useRouter()
loadMeta("Department Transfer")

const list = useDocList({
	doctype: "Department Transfer",
	fields: () => [
		"name",
		"docstatus",
		"employee",
		"employee_name",
		"company",
		"old_department",
		"new_department",
		"old_designation",
		"new_designation",
		"status",
		"workflow_state",
		"creation",
	],
	searchFields: ["employee_name", "employee", "name"],
	defaultSort: { field: "creation", order: "desc" },
	buildFilters: (state) => {
		const filters: Filter[] = []
		for (const key of ["employee", "company", "new_department", "status"]) {
			if (state.filters[key]) filters.push([key, "=", state.filters[key]])
		}
		if (state.filters.state) filters.push(["docstatus", "=", Number(state.filters.state)])
		return filters
	},
})

// A new transfer starts from the company and employee the list is filtered on
const newQuery = computed(() => {
	const query: Record<string, string> = {}
	for (const key of ["company", "employee"]) if (list.state.filters[key]) query[key] = list.state.filters[key]
	return query
})
const hasFilters = computed(() => !!list.state.search || Object.values(list.state.filters).some(Boolean))

const columns: Column[] = [
	{ key: "employee_name", label: "Employee", width: "minmax(220px,2fr)", sortable: true },
	{ key: "new_department", label: "Transfer", width: "minmax(240px,2.2fr)", sortable: true },
	{ key: "company", label: "Company", width: "minmax(130px,1.2fr)", sortable: true, hideOnMobile: true },
	{
		key: "creation",
		label: "Created",
		width: "110px",
		sortable: true,
		hideOnMobile: true,
		format: (v: any) => formatDateShort(v),
	},
	{ key: "status", label: "Status", width: "minmax(170px,1fr)" },
]
</script>
