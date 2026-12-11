<template>
	<div class="flex flex-col gap-5">
		<template v-for="(section, si) in sections" :key="si">
			<div v-if="section.fields.length">
				<h3 v-if="section.label" class="mb-3 text-[13px] font-medium text-ch-ink-2">{{ section.label }}</h3>
				<div class="grid grid-cols-[repeat(auto-fill,minmax(220px,1fr))] gap-2">
					<template v-for="field in section.fields" :key="field.fieldname">
					<div v-if="widgetFor(doctype, field)" class="col-span-full min-w-0">
						<component :is="widgetFor(doctype, field)" :doc="doc" />
					</div>
					<div
						v-else
						class="flex min-w-0 flex-col gap-0.5 rounded-3 bg-ch-subtle px-3 py-2"
						:class="field.fieldtype === 'Table' || TEXT_TYPES.includes(field.fieldtype) ? 'col-span-full' : ''"
					>
						<span class="text-[12px] text-ch-ink-3">{{ field.label }}</span>
						<template v-if="field.fieldtype === 'Table'">
							<div v-if="doc[field.fieldname]?.length" class="overflow-x-auto">
								<table class="mt-1 w-full min-w-[480px] text-[13px]">
									<thead class="text-left text-ch-ink-3">
										<tr>
											<th class="w-8 py-1 pr-3 font-normal">No.</th>
											<th v-for="col in childColumns(field)" :key="col.fieldname" class="py-1 pr-3 font-normal">
												{{ col.label }}
											</th>
										</tr>
									</thead>
									<tbody>
										<template v-for="(row, index) in doc[field.fieldname]" :key="row.name">
											<tr class="border-t border-ch-line">
												<td class="py-1 pr-3 tabular-nums text-ch-ink-3">{{ Number(index) + 1 }}</td>
												<td v-for="col in childColumns(field)" :key="col.fieldname" class="py-1 pr-3">
													{{ cellText(row, col) }}
												</td>
											</tr>
											<tr v-if="rowDetails(field, row).length">
												<td />
												<td :colspan="childColumns(field).length" class="pb-1.5 pr-3 text-[12.5px] text-ch-ink-2">
													<span v-for="detail in rowDetails(field, row)" :key="detail.label" class="mr-4 whitespace-pre-wrap">
														<span class="text-ch-ink-3">{{ detail.label }}:</span> {{ detail.value }}
													</span>
												</td>
											</tr>
										</template>
									</tbody>
								</table>
							</div>
							<span v-else class="text-[13.5px] text-ch-ink-4">—</span>
						</template>
						<RouterLink
							v-else-if="field.fieldtype === 'Link' && routeFor(field.options, doc[field.fieldname])"
							:to="routeFor(field.options, doc[field.fieldname])!"
							class="truncate text-[13.5px] text-ch-ink underline decoration-ch-line-2 underline-offset-2 hover:decoration-ch-ink"
						>
							{{ doc[field.fieldname] }}
						</RouterLink>
						<span
							v-else
							class="text-[13.5px] text-ch-ink"
							:class="TEXT_TYPES.includes(field.fieldtype) ? 'whitespace-pre-wrap' : 'truncate'"
							:title="String(display(field))"
						>
							{{ display(field) || "—" }}
						</span>
					</div>
					</template>
				</div>
			</div>
		</template>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { getMeta, MAX_TABLE_COLUMNS, NO_VALUE_TYPES, type DocField, type LayoutTab } from "@/data/meta"
import { stripHtml } from "@/data/api"
import { evaluateDependsOn } from "@/utils/dependsOn"
import { displayValue } from "@/utils/format"
import { routeFor } from "@/utils/routes"
import { widgetFor } from "./widgets"

const TEXT_TYPES = ["Small Text", "Text", "Long Text", "Text Editor"]

const props = defineProps<{
	doctype: string
	doc: Record<string, any>
	tab: LayoutTab
	hiddenFields?: string[]
	/** Show empty fields too. Off by default to keep long forms short. */
	showEmpty?: boolean
}>()

const sections = computed(() =>
	props.tab.sections
		.filter((s) => evaluateDependsOn(s.dependsOn, props.doc))
		.map((s) => ({
			label: s.label,
			fields: s.columns.flat().filter((f) => {
				if (f.hidden || f.fieldname === "naming_series") return false
				if (NO_VALUE_TYPES.includes(f.fieldtype) && !widgetFor(props.doctype, f)) return false
				if (props.hiddenFields?.includes(f.fieldname)) return false
				if (!evaluateDependsOn(f.depends_on, props.doc)) return false
				if (widgetFor(props.doctype, f)) return true
				const value = props.doc[f.fieldname]
				if (props.showEmpty) return true
				if (f.fieldtype === "Check") return true
				return !(value === null || value === undefined || value === "" || (Array.isArray(value) && !value.length))
			}),
		}))
)

function display(field: DocField) {
	const currency = field.fieldtype === "Currency" && field.options ? props.doc[field.options] : null
	return displayValue(props.doc[field.fieldname], field.fieldtype, currency)
}

// Text Editor cells hold HTML; the table shows their text
function cellText(row: Record<string, any>, col: DocField) {
	const value = row[col.fieldname]
	return typeof value === "string" && /<[a-z]/i.test(value) ? stripHtml(value) : displayValue(value, col.fieldtype)
}

function childFields(field: DocField) {
	return (getMeta(field.options || "")?.fields || []).filter((f) => !NO_VALUE_TYPES.includes(f.fieldtype) && !f.hidden)
}

function childColumns(field: DocField) {
	const fields = childFields(field)
	const listed = fields.filter((f) => f.in_list_view)
	return (listed.length ? listed : fields).slice(0, MAX_TABLE_COLUMNS)
}

/** A row's filled fields that have no column, such as its notes, shown under the row. */
function rowDetails(field: DocField, row: Record<string, any>) {
	const columns = childColumns(field)
	return childFields(field)
		.filter((f) => !columns.includes(f) && f.fieldtype !== "Check" && row[f.fieldname] !== null && row[f.fieldname] !== undefined && row[f.fieldname] !== "")
		.map((f) => ({ label: f.label, value: cellText(row, f) }))
}
</script>
