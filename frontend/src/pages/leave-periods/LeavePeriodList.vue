<template>
	<PageHeader :crumbs="[LEAVES_CRUMB, { label: 'Leave Period' }]">
		<template #actions>
			<Button
				v-if="can('Leave Period').create"
				variant="solid"
				icon-left="lucide-plus"
				label="New leave period"
				:route="{ name: 'LeavePeriodNew', query: list.state.filters.company ? { company: list.state.filters.company } : {} }"
			/>
		</template>
	</PageHeader>

	<FilterBar
		v-model:search="list.state.search"
		:total="list.total.value"
		:active="hasFilters"
		search-placeholder="Search leave period"
		noun="leave period"
		@clear="list.clearFilters"
	>
		<FilterLink v-model="list.state.filters.company" doctype="Company" placeholder="Company" />
		<FilterSelect
			v-model="list.state.filters.active"
			:options="[
				{ label: 'Active', value: '1' },
				{ label: 'Inactive', value: '0' },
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
		empty-icon="lucide-calendar-range"
		:empty-message="hasFilters ? 'No leave periods match these filters' : 'No leave periods created yet'"
		mobile-aside="is_active"
		@sort="list.toggleSort"
		@row-click="(row) => router.push(`/leave-periods/${encodeURIComponent(row.name)}`)"
		@clear-filters="list.clearFilters"
	>
		<template #cell-from_date="{ row }">
			<div class="min-w-0">
				<div class="truncate font-medium text-ch-ink">{{ formatDateShort(row.from_date) }} – {{ formatDateShort(row.to_date) }}</div>
				<div class="truncate text-[12px] text-ch-ink-3">{{ row.name }}</div>
			</div>
		</template>
		<template #cell-is_active="{ row }">
			<StatusBadge :tone="row.is_active ? 'green' : 'gray'" :status="row.is_active ? 'Active' : 'Inactive'" />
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

const router = useRouter()

const list = useDocList({
	doctype: "Leave Period",
	fields: ["name", "from_date", "to_date", "company", "is_active", "optional_holiday_list"],
	searchFields: ["name", "company"],
	defaultSort: { field: "from_date", order: "desc" },
	buildFilters: (state) => {
		const filters: Filter[] = []
		if (state.filters.company) filters.push(["company", "=", state.filters.company])
		if (state.filters.active) filters.push(["is_active", "=", Number(state.filters.active)])
		return filters
	},
})

const hasFilters = computed(() => !!list.state.search || Object.values(list.state.filters).some(Boolean))

const columns: Column[] = [
	{ key: "from_date", label: "Period", width: "minmax(220px,2fr)", sortable: true },
	{ key: "company", label: "Company", width: "minmax(140px,1.5fr)", sortable: true },
	{ key: "optional_holiday_list", label: "Optional holidays", width: "minmax(140px,1.5fr)", format: (v) => v || "—" },
	{ key: "is_active", label: "Status", width: "minmax(90px,0.8fr)", sortable: true },
]
</script>
