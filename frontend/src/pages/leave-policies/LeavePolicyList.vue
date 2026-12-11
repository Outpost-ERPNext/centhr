<template>
	<PageHeader :crumbs="[LEAVES_CRUMB, { label: 'Leave Policy' }]">
		<template #actions>
			<Button
				v-if="can('Leave Policy').create"
				variant="solid"
				icon-left="lucide-plus"
				label="New leave policy"
				:route="{ name: 'LeavePolicyNew' }"
			/>
		</template>
	</PageHeader>

	<FilterBar
		v-model:search="list.state.search"
		:total="list.total.value"
		:active="hasFilters"
		search-placeholder="Search leave policy"
		noun="leave policy"
		@clear="list.clearFilters"
	>
		<FilterLink v-if="readable('company')" v-model="list.state.filters.company" doctype="Company" placeholder="Company" />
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
		empty-icon="lucide-scroll-text"
		:empty-message="hasFilters ? 'No leave policies match these filters' : 'No leave policies created yet'"
		mobile-aside="docstatus"
		@sort="list.toggleSort"
		@row-click="(row) => router.push(`/leave-policies/${encodeURIComponent(row.name)}`)"
		@clear-filters="list.clearFilters"
	>
		<template #cell-title="{ row }">
			<div class="flex min-w-0 items-center gap-2.5">
				<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-ch-subtle text-ch-ink-2">
					<span class="lucide-scroll-text size-4" />
				</span>
				<div class="min-w-0">
					<div class="truncate font-medium text-ch-ink">{{ row.title }}</div>
					<div class="truncate text-[12px] text-ch-ink-3">{{ row.name }}</div>
				</div>
			</div>
		</template>
		<template #cell-docstatus="{ row }">
			<StatusBadge :status="docstatusLabel(row.docstatus)" />
		</template>
	</DataTable>

	<Pager v-model:page="list.state.page" v-model:page-size="list.state.pageSize" :total="list.total.value" />
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import { useRouter } from "vue-router"
import { Button } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import DataTable, { type Column } from "@/components/DataTable.vue"
import Pager from "@/components/Pager.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { getGroupCounts, useDocList, type Filter } from "@/data/list"
import { LEAVES_CRUMB } from "@/data/leaves"
import { can, useReadableFields } from "@/data/permissions"
import { docstatusLabel } from "@/utils/status"

const router = useRouter()

const { ready, readable } = useReadableFields("Leave Policy")

const list = useDocList({
	doctype: "Leave Policy",
	fields: () => ["name", "title", ...(readable("company") ? ["company"] : []), "docstatus"],
	ready,
	searchFields: ["title", "name"],
	defaultSort: { field: "title", order: "asc" },
	buildFilters: (state) => {
		const filters: Filter[] = []
		if (state.filters.company && readable("company")) filters.push(["company", "=", state.filters.company])
		if (state.filters.state) filters.push(["docstatus", "=", Number(state.filters.state)])
		return filters
	},
})

const hasFilters = computed(() => !!list.state.search || Object.values(list.state.filters).some(Boolean))

// One grouped count covers every row; empty when the user cannot read Leave Policy Assignment
const assignments = ref<Record<string, number>>({})
getGroupCounts("Leave Policy Assignment", "leave_policy", [["docstatus", "=", 1]])
	.then((c) => (assignments.value = c))
	.catch(() => undefined)

const columns = computed<Column[]>(() => [
	{ key: "title", label: "Leave policy", width: "minmax(240px,3fr)", sortable: true },
	...(readable("company")
		? [
				{
					key: "company",
					label: "Company",
					width: "minmax(160px,2fr)",
					sortable: true,
					hideOnMobile: true,
					format: (v: any) => v || "All companies",
				} as Column,
			]
		: []),
	{
		key: "assignments",
		label: "Assigned employees",
		width: "minmax(120px,1fr)",
		align: "right",
		format: (_, row) => String(assignments.value[row.name] || 0),
	},
	{ key: "docstatus", label: "Status", width: "minmax(90px,1fr)", sortable: true },
])
</script>
