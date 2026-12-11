<template>
	<PageHeader :crumbs="[{ label: 'Employees' }]">
		<template #actions>
			<ViewSwitcher v-model="view" :views="VIEWS" />
			<Button
				v-if="can('Employee').create"
				variant="solid"
				icon-left="lucide-plus"
				label="New employee"
				:route="{ name: 'EmployeeNew' }"
			/>
		</template>
	</PageHeader>

	<FilterBar
		v-model:search="list.state.search"
		:total="list.total.value"
		:active="hasFilters"
		search-placeholder="Search name or ID"
		noun="employee"
		@clear="list.clearFilters"
	>
		<FilterLink v-model="list.state.filters.company" doctype="Company" placeholder="Company" />
		<FilterLink v-model="list.state.filters.department" doctype="Department" placeholder="Department" />
		<FilterLink v-model="list.state.filters.designation" doctype="Designation" placeholder="Designation" />
		<FilterSelect
			v-model="list.state.filters.status"
			:options="selectOptions('Employee', 'status')"
			placeholder="Status"
		/>
		<FilterLink v-model="list.state.filters.grade" doctype="Employee Grade" placeholder="Grade" />
		<FilterBuilder v-model="ruleFilters" doctype="Employee" />
		<SortSelector
			v-model:field="list.state.sortField"
			v-model:order="list.state.sortOrder"
			:options="SORT_OPTIONS"
		/>
		<Popover v-if="view === 'report'" align="start">
			<template #trigger>
				<Button size="sm" variant="outline" icon-left="lucide-columns-3" label="Columns" />
			</template>
			<div class="flex max-h-80 w-64 flex-col gap-0.5 overflow-y-auto p-2">
				<label
					v-for="field in reportFieldOptions"
					:key="field.fieldname"
					class="flex items-center gap-2 rounded-3 px-2 py-1 text-[13px] text-ch-ink hover:bg-ch-hover"
				>
					<Checkbox
						:model-value="reportColumns.includes(field.fieldname)"
						:disabled="FIXED_REPORT_COLUMNS.includes(field.fieldname)"
						@update:model-value="toggleReportColumn(field.fieldname)"
					/>
					<span class="truncate">{{ field.label }}</span>
				</label>
			</div>
		</Popover>
	</FilterBar>

	<div
		v-if="selected.length && view !== 'kanban'"
		class="mx-5 mb-2 flex flex-wrap items-center gap-2 rounded-4 bg-ch-subtle px-3 py-2 text-[13px]"
	>
		<span class="font-medium">{{ selected.length }} selected</span>
		<Button
			v-if="can('Employee').export"
			size="sm"
			icon-left="lucide-download"
			label="Export"
			@click="exportOpen = true"
		/>
		<Button size="sm" variant="ghost" label="Clear selection" class="ml-auto" @click="selected = []" />
	</div>

	<EmployeeKanban
		v-if="view === 'kanban'"
		v-model:group-by="kanbanGroup"
		:rows="list.rows.value"
		:filters="currentFilters"
		:or-filters="searchFilters"
		@open="openEmployee"
		@changed="list.reload"
	/>

	<DataTable
		v-else-if="view === 'report'"
		v-model:selected="selected"
		selectable
		:columns="reportTableColumns"
		:rows="list.rows.value"
		:loading="list.loading.value"
		:error="list.error.value"
		:sort-field="list.state.sortField"
		:sort-order="list.state.sortOrder"
		:show-clear="hasFilters"
		:min-width="`${reportTableColumns.length * 140}px`"
		empty-icon="lucide-users"
		empty-message="No employees match these filters"
		@sort="list.toggleSort"
		@row-click="openEmployee"
		@clear-filters="list.clearFilters"
	>
		<template #cell-modified="{ row }">
			<span :title="formatDateTime(row.modified)">{{ timeAgo(row.modified) }}</span>
		</template>
	</DataTable>

	<DataTable
		v-else
		v-model:selected="selected"
		selectable
		:columns="columns"
		:rows="list.rows.value"
		:loading="list.loading.value"
		:error="list.error.value"
		:sort-field="list.state.sortField"
		:sort-order="list.state.sortOrder"
		:show-clear="hasFilters"
		empty-icon="lucide-users"
		empty-message="No employees match these filters"
		mobile-aside="status"
		@sort="list.toggleSort"
		@row-click="openEmployee"
		@clear-filters="list.clearFilters"
	>
		<template #cell-employee_name="{ row }">
			<div class="flex min-w-0 items-center gap-2.5">
				<Avatar :image="row.image || undefined" :label="row.employee_name" size="md" shape="circle" />
				<div class="min-w-0">
					<div class="truncate font-medium text-ch-ink">{{ row.employee_name }}</div>
					<div class="truncate text-[12px] text-ch-ink-3">{{ row.designation }}</div>
				</div>
			</div>
		</template>
		<template #cell-status="{ row }">
			<StatusBadge doctype="Employee" :status="row.status" />
		</template>
		<template #cell-modified="{ row }">
			<span class="text-ch-ink-3" :title="formatDateTime(row.modified)">{{ timeAgo(row.modified) }}</span>
		</template>
		<template #cell-quick_view="{ row }">
			<div class="flex justify-end" @click.stop>
				<Button size="sm" icon="lucide-eye" aria-label="Quick view" tooltip="Quick view" @click="quickView = row.name" />
			</div>
		</template>
	</DataTable>

	<Pager
		v-model:page="list.state.page"
		v-model:page-size="list.state.pageSize"
		:total="list.total.value"
	/>

	<EmployeeQuickView :employee="quickView" @close="quickView = null" />
	<ExportDialog v-model:open="exportOpen" doctype="Employee" :names="selected" :filters="currentFilters" />
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { useRouter } from "vue-router"
import { Avatar, Button, Checkbox, Popover } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import FilterBar from "@/components/FilterBar.vue"
import FilterBuilder from "@/components/FilterBuilder.vue"
import FilterLink from "@/components/FilterLink.vue"
import FilterSelect from "@/components/FilterSelect.vue"
import SortSelector from "@/components/SortSelector.vue"
import ViewSwitcher from "@/components/ViewSwitcher.vue"
import DataTable, { type Column } from "@/components/DataTable.vue"
import EmployeeKanban from "./EmployeeKanban.vue"
import EmployeeQuickView from "@/components/EmployeeQuickView.vue"
import ExportDialog from "@/components/ExportDialog.vue"
import Pager from "@/components/Pager.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { useDocList, type Filter, type ListState } from "@/data/list"
import { getMeta, loadMeta, NO_VALUE_TYPES, selectOptions } from "@/data/meta"
import { can, getReadableFields } from "@/data/permissions"
import { displayValue, formatDate, formatDateTime, timeAgo } from "@/utils/format"
import { readStorage, writeStorage } from "@/utils/storage"

const router = useRouter()
loadMeta("Employee")

const VIEWS = [
	{ value: "list", label: "List", icon: "lucide-list" },
	{ value: "report", label: "Report", icon: "lucide-table" },
	{ value: "kanban", label: "Kanban", icon: "lucide-square-kanban" },
]
const SORT_OPTIONS = [
	{ field: "modified", label: "Last Updated On" },
	{ field: "creation", label: "Created On" },
	{ field: "employee_name", label: "Name" },
	{ field: "name", label: "ID" },
	{ field: "date_of_joining", label: "Date of Joining" },
]
// Quick filters; the masters' "Active employees" links filter on the last four through the URL
const QUICK_FILTERS = [
	"company",
	"department",
	"designation",
	"status",
	"grade",
	"cost_center",
	"channel",
	"employment_type",
	"gender",
] as const
const LIST_FIELDS = [
	"name",
	"employee_name",
	"image",
	"designation",
	"company",
	"department",
	"grade",
	"status",
	"employment_type",
	"date_of_joining",
	"modified",
]
const FIXED_REPORT_COLUMNS = ["name", "employee_name"]
const DEFAULT_REPORT_COLUMNS = [
	"name",
	"employee_name",
	"company",
	"department",
	"designation",
	"status",
	"date_of_joining",
	"modified",
]
const STANDARD_FIELDS = [
	{ fieldname: "name", fieldtype: "Data", label: "ID" },
	{ fieldname: "modified", fieldtype: "Datetime", label: "Last Updated On" },
	{ fieldname: "creation", fieldtype: "Datetime", label: "Created On" },
]
const REPORT_SKIPPED_TYPES = [...NO_VALUE_TYPES, "Table", "Table MultiSelect", "Password", "Signature", "Text Editor"]

// Per-viewer settings, like the view a Desk user last opened
const view = ref(readView())
const kanbanGroup = ref(readStorage("centhr.employees.kanban_group", "status"))
const reportColumns = ref<string[]>(readReportColumns())
watch(view, (value) => writeStorage("centhr.employees.view", value))
watch(kanbanGroup, (value) => writeStorage("centhr.employees.kanban_group", value))

const readable = ref<string[]>([])
const readableReady = getReadableFields("Employee").then((f) => (readable.value = f))
const isReadable = (field: string) => !readable.value.length || readable.value.includes(field)

const list = useDocList({
	doctype: "Employee",
	ready: readableReady,
	fields: () =>
		view.value === "report"
			? [...new Set([...LIST_FIELDS, ...reportColumns.value.filter(isReadable)])]
			: LIST_FIELDS,
	searchFields: ["employee_name", "name"],
	defaultSort: { field: "modified", order: "desc" },
	buildFilters,
})

function buildFilters(state: ListState): Filter[] {
	return [
		...QUICK_FILTERS.filter((key) => state.filters[key]).map((key) => [key, "=", state.filters[key]] as Filter),
		...parseRules(state.filters.filters),
	]
}

/** The Filter button's rules, kept in the URL as JSON with the quick filters. */
function parseRules(value: string | undefined): Filter[] {
	if (!value) return []
	try {
		const rules = JSON.parse(value)
		return Array.isArray(rules) ? rules.filter((r) => Array.isArray(r) && r.length === 3) : []
	} catch {
		return []
	}
}

const ruleFilters = computed<Filter[]>({
	get: () => parseRules(list.state.filters.filters),
	set: (rules) => {
		list.state.filters.filters = rules.length ? JSON.stringify(rules) : ""
	},
})

const currentFilters = computed(() => buildFilters(list.state))
const searchFilters = computed<Filter[]>(() => {
	const search = list.state.search.trim()
	return search ? ["employee_name", "name"].map((f) => [f, "like", `%${search}%`] as Filter) : []
})

const hasFilters = computed(() => !!list.state.search || Object.values(list.state.filters).some(Boolean))

// The Report view loads its own columns
watch(
	() => [view.value, reportColumns.value.join()],
	([now], [before]) => {
		if (now === "report" || before === "report") list.reload()
	}
)

// Ticked rows; a new page, filter or view starts with none
const selected = ref<string[]>([])
watch([() => list.rows.value, view], () => (selected.value = []))
// Frappe's Export Data dialog, opened from the ticked rows like Actions > Export in Desk
const exportOpen = ref(false)

// The employee whose quick view is open; a row click still opens the full profile
const quickView = ref<string | null>(null)

function openEmployee(row: Record<string, any>) {
	router.push(`/employees/${encodeURIComponent(row.name)}`)
}

function readView(): string {
	const value = readStorage("centhr.employees.view", "list")
	return VIEWS.some((v) => v.value === value) ? value : "list"
}

function readReportColumns(): string[] {
	try {
		const value = JSON.parse(readStorage("centhr.employees.report_columns", ""))
		if (Array.isArray(value) && value.length) return [...new Set([...FIXED_REPORT_COLUMNS, ...value])]
	} catch {
		// No saved columns yet
	}
	return DEFAULT_REPORT_COLUMNS
}

function toggleReportColumn(fieldname: string) {
	reportColumns.value = reportColumns.value.includes(fieldname)
		? reportColumns.value.filter((f) => f !== fieldname)
		: [...reportColumns.value, fieldname]
	writeStorage("centhr.employees.report_columns", JSON.stringify(reportColumns.value))
}

const reportFieldOptions = computed(() => {
	const docFields = (getMeta("Employee")?.fields || []).filter(
		(f) => !REPORT_SKIPPED_TYPES.includes(f.fieldtype) && !f.hidden && isReadable(f.fieldname)
	)
	return [...STANDARD_FIELDS, ...docFields].map((f) => ({ ...f, label: f.label || f.fieldname }))
})

const reportTableColumns = computed<Column[]>(() =>
	reportColumns.value
		.map((fieldname) => reportFieldOptions.value.find((f) => f.fieldname === fieldname))
		.filter((f) => !!f)
		.map((f) => ({
			key: f.fieldname,
			label: f.label,
			width: f.fieldname === "employee_name" ? "minmax(180px,2fr)" : "minmax(120px,1fr)",
			sortable: true,
			format: (value: any) => displayValue(value, f.fieldtype),
		}))
)

const columns: Column[] = [
	{ key: "employee_name", label: "Name", width: "minmax(200px,2.2fr)", sortable: true },
	{ key: "name", label: "ID", width: "minmax(110px,1.1fr)", sortable: true, class: "text-ch-ink-2" },
	{ key: "company", label: "Company", width: "minmax(120px,1.4fr)", sortable: true },
	{ key: "department", label: "Department", width: "minmax(120px,1.4fr)", sortable: true },
	{ key: "grade", label: "Grade", width: "minmax(60px,0.8fr)", sortable: true },
	{ key: "status", label: "Status", width: "minmax(90px,1fr)", sortable: true },
	{
		key: "date_of_joining",
		label: "Joined",
		width: "minmax(100px,1fr)",
		sortable: true,
		format: (v) => formatDate(v),
	},
	{
		key: "modified",
		label: "Updated",
		width: "minmax(80px,0.8fr)",
		sortable: true,
		align: "right",
		format: (v) => timeAgo(v),
		hideOnMobile: true,
	},
	{ key: "quick_view", label: "", width: "52px", align: "right" },
]
</script>
