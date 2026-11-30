<template>
	<div class="flex items-center gap-2 px-5 pb-2">
		<span class="text-[13px] text-ch-ink-3">Group by</span>
		<div class="w-40">
			<Select v-model="groupBy" :options="GROUP_FIELDS" size="sm" aria-label="Group by" />
		</div>
	</div>

	<div v-if="error" class="mx-5 my-6 rounded-5 bg-ch-red-bg px-4 py-3 text-sm text-ch-red-ink" role="alert">
		{{ error }}
	</div>
	<div v-else class="flex min-h-0 flex-1 gap-3 overflow-x-auto px-5 pb-3">
		<section
			v-for="column in columns"
			:key="column.value"
			class="flex max-h-full w-64 shrink-0 flex-col rounded-5 bg-ch-subtle"
			:class="dropTarget === column.value ? 'ring-2 ring-[var(--ch-line-2)]' : ''"
			:aria-label="column.label"
			@dragover.prevent="canDrag && (dropTarget = column.value)"
			@dragleave="dropTarget === column.value && (dropTarget = null)"
			@drop.prevent="drop(column.value)"
		>
			<header class="flex items-center justify-between px-3 py-2 text-[13px]">
				<span class="truncate font-medium text-ch-ink">{{ column.label }}</span>
				<span class="tabular-nums text-ch-ink-3">{{ column.count }}</span>
			</header>
			<div class="flex min-h-12 flex-col gap-2 overflow-y-auto px-2 pb-2">
				<button
					v-for="row in column.rows"
					:key="row.name"
					class="flex items-center gap-2.5 rounded-4 bg-ch-surface p-2.5 text-left shadow-ch-xs hover:bg-ch-hover"
					:class="[canDrag ? 'cursor-grab' : '', moving === row.name ? 'opacity-50' : '']"
					:draggable="canDrag"
					@dragstart="dragged = row"
					@dragend="dragged = null; dropTarget = null"
					@click="$emit('open', row)"
				>
					<Avatar :image="row.image || undefined" :label="row.employee_name" size="md" shape="circle" />
					<div class="min-w-0">
						<div class="truncate text-[13.5px] font-medium text-ch-ink">{{ row.employee_name }}</div>
						<div class="truncate text-[12px] text-ch-ink-3">
							{{ [row.name, row.designation].filter(Boolean).join(" · ") }}
						</div>
					</div>
				</button>
				<p v-if="column.count > column.rows.length" class="px-1 text-[12px] text-ch-ink-3">
					{{ column.count - column.rows.length }} more; use Load More below
				</p>
			</div>
		</section>
	</div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Avatar, Select, toast } from "frappe-ui"
import { api } from "@/data/api"
import { getList, type Filter } from "@/data/list"
import { selectOptions } from "@/data/meta"
import { can } from "@/data/permissions"

const props = defineProps<{
	rows: Record<string, any>[]
	filters: Filter[]
	orFilters: Filter[]
}>()
const emit = defineEmits<{ open: [row: Record<string, any>]; changed: [] }>()
const groupBy = defineModel<string>("groupBy", { required: true })

const GROUP_FIELDS = [
	{ label: "Status", value: "status" },
	{ label: "Department", value: "department" },
	{ label: "Designation", value: "designation" },
	{ label: "Grade", value: "grade" },
	{ label: "Company", value: "company" },
	{ label: "Employment Type", value: "employment_type" },
]

const counts = ref<Record<string, number>>({})
const error = ref<string | null>(null)
const dragged = ref<Record<string, any> | null>(null)
const dropTarget = ref<string | null>(null)
const moving = ref<string | null>(null)
const canDrag = computed(() => can("Employee").write)

// Counts for the whole filtered list, not only the loaded rows
async function loadCounts() {
	const field = groupBy.value
	error.value = null
	try {
		const rows = await getList<Record<string, any>>({
			doctype: "Employee",
			fields: [field, { COUNT: "*", as: "count" }],
			filters: props.filters,
			or_filters: props.orFilters,
			group_by: field,
			limit: 0,
		})
		if (field === groupBy.value) counts.value = Object.fromEntries(rows.map((r) => [r[field] ?? "", r.count]))
	} catch (e: any) {
		error.value = e?.messages?.[0] || e?.message || "Could not load the board"
	}
}
watch(() => [groupBy.value, JSON.stringify(props.filters), JSON.stringify(props.orFilters)], loadCounts, {
	immediate: true,
})

const columns = computed(() => {
	const field = groupBy.value
	// Status shows every option, so an empty column is still a drop target
	const values = field === "status" ? selectOptions("Employee", "status") : []
	const byCount = Object.keys(counts.value).sort((a, b) => counts.value[b]! - counts.value[a]!)
	const all = [...new Set([...values, ...byCount.filter((v) => v !== ""), ...(byCount.includes("") ? [""] : [])])]
	return all.map((value) => ({
		value,
		label: value || "Not set",
		count: counts.value[value] || 0,
		rows: props.rows.filter((row) => (row[field] ?? "") === value),
	}))
})

async function drop(value: string) {
	const row = dragged.value
	dropTarget.value = null
	if (!row || !canDrag.value || (row[groupBy.value] ?? "") === value) return
	moving.value = row.name
	try {
		await api("frappe.client.set_value", {
			doctype: "Employee",
			name: row.name,
			fieldname: groupBy.value,
			value: value || null,
		})
		toast.success(`${row.employee_name} moved to ${value || "Not set"}`)
		await loadCounts()
		emit("changed")
	} catch {
		// api() shows the server's message; the card stays in its column
	} finally {
		moving.value = null
	}
}
</script>
