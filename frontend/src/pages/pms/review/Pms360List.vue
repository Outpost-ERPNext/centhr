<template>
	<PageHeader :crumbs="[{ label: 'Weight & 360° Assignment' }]">
		<template #actions>
			<Button v-if="can('PMS 360 Degree').create" variant="solid" icon-left="lucide-plus" label="New 360 review" :route="{ name: 'Pms360New' }" />
		</template>
	</PageHeader>

	<FilterBar v-model:search="list.state.search" :total="list.total.value" :active="hasFilters" search-placeholder="Search" noun="review" @clear="list.clearFilters">
		<FilterLink v-model="list.state.filters.company" doctype="Company" placeholder="Company" />
		<FilterLink v-model="list.state.filters.fiscal_year" doctype="Fiscal Year" placeholder="Fiscal year" />
	</FilterBar>

	<DataTable
		:columns="columns"
		:rows="rows"
		:loading="list.loading.value"
		:error="list.error.value"
		:sort-field="list.state.sortField"
		:sort-order="list.state.sortOrder"
		:show-clear="hasFilters"
		min-width="900px"
		empty-icon="lucide-orbit"
		:empty-message="hasFilters ? 'No 360 reviews match these filters' : 'No 360 review set up yet'"
		@sort="list.toggleSort"
		@row-click="(row) => router.push(routeFor('PMS 360 Degree', row.review)!)"
		@clear-filters="list.clearFilters"
	>
		<template #cell-superior_weight="{ row }"><WeightCell :included="!!row.superior" :weight="row.superior_weight" /></template>
		<template #cell-submitted="{ row }"><StatusBadge v-if="row.department" pill :tone="row.submitted ? 'green' : 'amber'" :status="row.submitted ? 'Submitted' : 'Not submitted'" /></template>
		<template #cell-peers_weight="{ row }"><WeightCell :included="!!row.peers" :weight="row.peers_weight" /></template>
	</DataTable>

	<Pager v-model:page="list.state.page" v-model:page-size="list.state.pageSize" :total="list.total.value" />
</template>

<script setup lang="ts">
import { computed } from "vue"
import { useRouter } from "vue-router"
import { Button } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import DataTable, { type Column } from "@/components/DataTable.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterLink from "@/components/FilterLink.vue"
import Pager from "@/components/Pager.vue"
import { useDocList, type Filter } from "@/data/list"
import { can } from "@/data/permissions"
import StatusBadge from "@/components/StatusBadge.vue"
import WeightCell from "./WeightCell.vue"
import { routeFor } from "@/utils/routes"

const router = useRouter()

const list = useDocList({
	doctype: "PMS 360 Degree",
	fields: ["name", "company", "fiscal_year", "quarter", { departments: ["department", "superior", "superior_weight", "peers", "peers_weight", "submitted"] }],
	searchFields: ["name"],
	defaultSort: { field: "creation", order: "desc" },
	buildFilters: (state) => {
		const filters: Filter[] = []
		for (const field of ["company", "fiscal_year"]) {
			if (state.filters[field]) filters.push([field, "=", state.filters[field]])
		}
		return filters
	},
})

/** One line per department of each review; a review without departments keeps one of its own. */
const rows = computed(() =>
	list.rows.value.flatMap((review: Record<string, any>) => {
		const { departments, ...shared } = review
		const lines: Record<string, any>[] = departments?.length ? departments : [{}]
		return lines.map((line, index) => ({ ...line, ...shared, review: review.name, name: `${review.name}-${index}` }))
	})
)

const hasFilters = computed(() => !!list.state.search || Object.values(list.state.filters).some(Boolean))

const columns: Column[] = [
	{ key: "department", label: "Department", width: "minmax(200px,2fr)", format: (v) => v || "—" },
	{ key: "company", label: "Company", width: "minmax(160px,1.4fr)", sortable: true },
	{ key: "quarter", label: "Quarter", width: "90px", sortable: true },
	{ key: "fiscal_year", label: "Fiscal year", width: "120px", sortable: true },
	{ key: "superior_weight", label: "Line manager", width: "130px" },
	{ key: "peers_weight", label: "Peers", width: "110px" },
	{ key: "submitted", label: "Status", width: "120px" },
]
</script>
