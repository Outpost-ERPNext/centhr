<template>
	<Dialog v-model:open="open" title="Export Data" size="2xl">
		<div class="flex flex-col gap-4 text-[13px]">
			<div class="grid gap-3 sm:grid-cols-2">
				<FormControl v-model="fileType" type="select" label="File Type" :options="FILE_TYPES" />
				<div class="flex flex-col gap-1.5">
					<FormControl v-model="exportRecords" type="select" label="Export Type" :options="EXPORT_TYPES" />
					<span class="text-[12px] text-ch-ink-3">{{ countMessage }}</span>
				</div>
			</div>
			<div v-if="exportRecords === 'by_filter'" class="flex items-center gap-2">
				<FilterBuilder v-model="exportFilters" :doctype="doctype" />
				<span class="text-ch-ink-3">{{ exportFilters.length ? "" : "No filters: every record is exported" }}</span>
			</div>

			<div class="flex flex-col gap-2 border-t border-ch-line pt-3">
				<input
					v-model="search"
					type="search"
					placeholder="Search"
					aria-label="Search fields"
					class="h-7 w-full rounded-4 border-0 bg-ch-subtle py-0 pl-2 pr-2 text-[13px] leading-7 text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
				/>
				<div class="flex gap-2">
					<Button size="sm" label="Select All" @click="setAll(true)" />
					<Button size="sm" label="Unselect All" @click="setAll(false)" />
				</div>
			</div>

			<div class="flex max-h-[50vh] flex-col gap-4 overflow-y-auto pr-1">
				<section v-for="group in groups" :key="group.fieldname" class="flex flex-col gap-1.5">
					<h6 class="text-[12px] font-medium uppercase tracking-wide text-ch-ink-3">{{ group.label }}</h6>
					<div class="grid grid-cols-1 gap-x-4 gap-y-0.5 sm:grid-cols-2">
						<label
							v-for="field in visibleFields(group)"
							:key="field.fieldname"
							class="flex items-center gap-2 rounded-3 px-1.5 py-1 hover:bg-ch-hover"
							:title="field.fieldname"
						>
							<Checkbox
								:model-value="isChecked(group, field.fieldname)"
								@update:model-value="toggle(group, field.fieldname)"
							/>
							<span class="truncate" :class="field.mandatory ? 'text-ch-red-ink' : 'text-ch-ink'">{{ field.label }}</span>
						</label>
					</div>
				</section>
			</div>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" :label="exportLabel" :disabled="!parentChecked" :loading="exporting" @click="exportRecordsFile" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue"
import { Button, Checkbox, Dialog, FormControl } from "frappe-ui"
import FilterBuilder from "@/components/FilterBuilder.vue"
import { api, downloadFile } from "@/data/api"
import { getMeta, loadMeta, NO_VALUE_TYPES, type DocField } from "@/data/meta"
import type { Filter } from "@/data/list"

/**
 * Frappe's Export Data dialog of a Desk list, on the same endpoints, so the file is the same as the
 * one Desk gives: the DocType's fields and its child tables', as Excel or CSV.
 */
const props = defineProps<{
	doctype: string
	/** Ticked rows; the export starts as these records, like Actions > Export in Desk. */
	names?: string[]
	/** The list's filters, used when no rows are ticked. */
	filters?: Filter[]
}>()
const open = defineModel<boolean>("open", { default: false })

const METHOD = "frappe.core.doctype.data_import.data_import"
const FILE_TYPES = ["Excel", "CSV"]
const EXPORT_TYPES = [
	{ label: "All Records", value: "all" },
	{ label: "Filtered Records", value: "by_filter" },
	{ label: "5 Records", value: "5_records" },
]
// The fields Desk leaves out of the picker (get_columns_for_picker)
const SKIPPED_TYPES = [...NO_VALUE_TYPES, "Table", "Table MultiSelect"]

interface PickerField {
	fieldname: string
	label: string
	mandatory: boolean
}
interface Group {
	/** The parent DocType's name, or the child table's fieldname, as download_template expects. */
	fieldname: string
	label: string
	fields: PickerField[]
}

const fileType = ref("CSV")
const exportRecords = ref("by_filter")
const exportFilters = ref<Filter[]>([])
const search = ref("")
const checked = reactive<Record<string, string[]>>({})
const count = ref<number | null>(null)
const exporting = ref(false)

const groups = computed<Group[]>(() => {
	const meta = getMeta(props.doctype)
	if (!meta) return []
	const out: Group[] = [{ fieldname: props.doctype, label: props.doctype, fields: pickerFields(meta.fields) }]
	for (const df of meta.fields.filter((f) => f.fieldtype === "Table" && f.options)) {
		const child = getMeta(df.options!)
		const label = `${df.label || df.fieldname} (${df.options})${df.reqd ? " (1 row mandatory)" : ""}`
		out.push({ fieldname: df.fieldname, label, fields: pickerFields(child?.fields || []) })
	}
	return out
})

function pickerFields(fields: DocField[]): PickerField[] {
	const docFields = fields
		.filter((f) => !SKIPPED_TYPES.includes(f.fieldtype) && !["lft", "rgt"].includes(f.fieldname) && !f.is_virtual)
		.map((f) => ({ fieldname: f.fieldname, label: f.label || f.fieldname, mandatory: false }))
	return [{ fieldname: "name", label: "ID", mandatory: true }, ...docFields]
}

// Each time it opens: the ticked rows (or the list's filters) and every field, like Desk
watch(open, async (isOpen) => {
	if (!isOpen) return
	search.value = ""
	fileType.value = "CSV"
	exportRecords.value = "by_filter"
	exportFilters.value = props.names?.length ? [["name", "in", [...props.names]]] : [...(props.filters || [])]
	await loadMeta(props.doctype, { refresh: true })
	setAll(true)
})

const visibleFields = (group: Group) => {
	const term = search.value.trim().toLowerCase()
	return term ? group.fields.filter((f) => f.label.toLowerCase().includes(term)) : group.fields
}

const isChecked = (group: Group, fieldname: string) => (checked[group.fieldname] || []).includes(fieldname)

function toggle(group: Group, fieldname: string) {
	const list = checked[group.fieldname] || []
	checked[group.fieldname] = list.includes(fieldname) ? list.filter((f) => f !== fieldname) : [...list, fieldname]
}

/** Select All / Unselect All act on the fields the search shows, as in Desk. */
function setAll(value: boolean) {
	for (const group of groups.value) {
		const shown = visibleFields(group).map((f) => f.fieldname)
		const rest = (checked[group.fieldname] || []).filter((f) => !shown.includes(f))
		checked[group.fieldname] = value ? [...rest, ...shown] : rest
	}
}

const parentChecked = computed(() => (checked[props.doctype] || []).length > 0)

// "N records will be exported", from the same count Desk shows
let countRequest = 0
watch(
	() => [open.value, exportRecords.value, JSON.stringify(exportFilters.value)],
	async () => {
		if (!open.value) return
		const id = ++countRequest
		if (exportRecords.value === "5_records") {
			count.value = 5
			return
		}
		count.value = null
		const filters = exportRecords.value === "by_filter" ? exportFilters.value : undefined
		const value = await api<number>(`${METHOD}.get_export_count`, { doctype: props.doctype, filters }).catch(() => null)
		if (id === countRequest) count.value = value
	}
)

const countMessage = computed(() => {
	if (count.value === null) return ""
	if (count.value === 0) return "No records will be exported"
	return count.value === 1 ? "1 record will be exported" : `${count.value} records will be exported`
})

const exportLabel = computed(() => {
	if (!count.value) return "Export"
	return count.value === 1 ? "Export 1 record" : `Export ${count.value} records`
})

async function exportRecordsFile() {
	exporting.value = true
	try {
		// Fields in the order the picker lists them
		const exportFields = Object.fromEntries(
			groups.value.map((g) => [g.fieldname, g.fields.map((f) => f.fieldname).filter((f) => isChecked(g, f))])
		)
		await downloadFile(`${METHOD}.download_template`, {
			doctype: props.doctype,
			file_type: fileType.value,
			export_records: exportRecords.value,
			export_fields: exportFields,
			export_filters: exportRecords.value === "by_filter" ? exportFilters.value : undefined,
		})
		open.value = false
	} catch {
		// downloadFile already showed the server's message
	} finally {
		exporting.value = false
	}
}
</script>
