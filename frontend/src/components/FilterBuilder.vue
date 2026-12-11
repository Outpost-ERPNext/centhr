<template>
	<Popover v-model:open="open" align="start">
		<template #trigger>
			<Button size="sm" icon-left="lucide-filter" :variant="modelValue.length ? 'subtle' : 'outline'">
				Filter<span v-if="modelValue.length" class="tabular-nums"> · {{ modelValue.length }}</span>
			</Button>
		</template>
		<div class="flex w-[min(560px,calc(100vw-32px))] flex-col gap-2 p-3">
			<p v-if="!rules.length" class="py-2 text-[13px] text-ch-ink-3">No filters applied</p>
			<div v-for="(rule, index) in rules" :key="index" class="flex flex-wrap items-center gap-2 sm:flex-nowrap">
				<select
					:value="rule.field"
					aria-label="Field"
					:class="selectClass"
					class="w-full sm:w-44"
					@change="setField(rule, ($event.target as HTMLSelectElement).value)"
				>
					<option value="" disabled>Field</option>
					<option v-for="field in fields" :key="field.fieldname" :value="field.fieldname">
						{{ field.label || field.fieldname }}
					</option>
				</select>
				<select v-model="rule.op" aria-label="Operator" :class="selectClass" class="w-[calc(50%-4px)] sm:w-32">
					<option v-for="op in operators(rule.field)" :key="op" :value="op">{{ OPERATOR_LABELS[op] }}</option>
				</select>
				<div class="flex min-w-0 flex-1 items-center gap-1">
					<template v-if="!NO_VALUE_OPS.includes(rule.op)">
						<LinkField
							v-if="fieldOf(rule.field)?.fieldtype === 'Link' && !TEXT_OPS.includes(rule.op)"
							v-model="rule.value"
							:doctype="fieldOf(rule.field)!.options!"
							size="sm"
							class="w-full"
						/>
						<select
							v-else-if="choices(rule.field) && !LIST_OPS.includes(rule.op)"
							v-model="rule.value"
							aria-label="Value"
							:class="selectClass"
							class="w-full"
						>
							<option v-for="c in choices(rule.field)" :key="c.value" :value="c.value">{{ c.label }}</option>
						</select>
						<template v-else-if="isDate(rule.field)">
							<input v-model="rule.value" type="date" aria-label="Value" :class="inputClass" class="w-full min-w-0" />
							<input
								v-if="rule.op === 'between'"
								v-model="rule.value2"
								type="date"
								aria-label="To"
								:class="inputClass"
								class="w-full min-w-0"
							/>
						</template>
						<input
							v-else
							v-model="rule.value"
							:type="isNumber(rule.field) && !LIST_OPS.includes(rule.op) ? 'number' : 'text'"
							:placeholder="LIST_OPS.includes(rule.op) ? 'Values separated by commas' : undefined"
							aria-label="Value"
							:class="inputClass"
							class="w-full"
						/>
					</template>
				</div>
				<Button size="sm" variant="ghost" icon="lucide-x" aria-label="Remove filter" @click="rules.splice(index, 1)" />
			</div>
			<div class="flex items-center gap-2 border-t border-ch-line pt-2">
				<Button size="sm" variant="ghost" icon-left="lucide-plus" label="Add a filter" @click="addRule" />
				<Button v-if="rules.length" size="sm" variant="ghost" label="Clear filters" @click="clear" />
				<Button class="ml-auto" size="sm" variant="solid" label="Apply" @click="apply" />
			</div>
		</div>
	</Popover>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Popover } from "frappe-ui"
import LinkField from "./fields/LinkField.vue"
import { getMeta, loadMeta, NO_VALUE_TYPES, type DocField } from "@/data/meta"
import { getReadableFields } from "@/data/permissions"
import type { Filter } from "@/data/list"

/** Rules on any field of a DocType, like the Filter button of a Desk list. */
const props = defineProps<{ doctype: string; modelValue: Filter[] }>()
const emit = defineEmits<{ "update:modelValue": [filters: Filter[]] }>()

interface Rule {
	field: string
	op: string
	value: any
	value2?: string
}

const OPERATOR_LABELS: Record<string, string> = {
	"=": "Equals",
	"!=": "Not equals",
	like: "Like",
	"not like": "Not like",
	in: "In",
	"not in": "Not in",
	">": ">",
	"<": "<",
	">=": ">=",
	"<=": "<=",
	between: "Between",
	"is set": "Is set",
	"is not set": "Is not set",
}
const NO_VALUE_OPS = ["is set", "is not set"]
// Operators that take a list of values, typed as one comma-separated text
const LIST_OPS = ["in", "not in"]
// Operators whose value is free text, even on a Link field
const TEXT_OPS = ["like", "not like", ...LIST_OPS]
const NUMBER_TYPES = ["Int", "Float", "Currency", "Percent"]
const DATE_TYPES = ["Date", "Datetime"]
const SKIPPED_TYPES = [...NO_VALUE_TYPES, "Table", "Table MultiSelect", "Attach", "Attach Image", "Password", "Signature"]
const STANDARD_FIELDS: DocField[] = [
	{ fieldname: "name", fieldtype: "Data", label: "ID" },
	{ fieldname: "modified", fieldtype: "Datetime", label: "Last Updated On" },
	{ fieldname: "creation", fieldtype: "Datetime", label: "Created On" },
]

// The forms plugin of the frappe-ui preset pads selects and inputs for a 40px box; reset it to the 28px sm size
const inputClass =
	"h-7 rounded-4 border-0 bg-ch-subtle py-0 pl-2 pr-2 text-[13px] leading-7 text-ch-ink focus:ring-2 focus:ring-[var(--ch-line-2)]"
// A select keeps room on the right for its chevron
const selectClass =
	"h-7 truncate rounded-4 border-0 bg-ch-subtle bg-[length:1rem_1rem] bg-[position:right_0.375rem_center] py-0 pl-2 pr-7 text-[13px] leading-7 text-ch-ink focus:ring-2 focus:ring-[var(--ch-line-2)]"

const open = ref(false)
const rules = ref<Rule[]>([])
const readable = ref<string[]>([])
loadMeta(props.doctype)
getReadableFields(props.doctype).then((f) => (readable.value = f))

const fields = computed<DocField[]>(() => {
	const docFields = (getMeta(props.doctype)?.fields || []).filter(
		(f) =>
			!SKIPPED_TYPES.includes(f.fieldtype) &&
			!f.hidden &&
			(!readable.value.length || readable.value.includes(f.fieldname))
	)
	return [...STANDARD_FIELDS, ...docFields]
})

// Show the applied filters each time the popover opens
watch(open, (isOpen) => {
	if (isOpen) rules.value = props.modelValue.map(toRule)
})

function fieldOf(fieldname: string) {
	return fields.value.find((f) => f.fieldname === fieldname)
}

const isDate = (fieldname: string) => DATE_TYPES.includes(fieldOf(fieldname)?.fieldtype || "")
const isNumber = (fieldname: string) => NUMBER_TYPES.includes(fieldOf(fieldname)?.fieldtype || "")

function operators(fieldname: string): string[] {
	const type = fieldOf(fieldname)?.fieldtype || "Data"
	if (type === "Check") return ["="]
	if (DATE_TYPES.includes(type)) return ["=", ">", "<", ">=", "<=", "between", "is set", "is not set"]
	if (NUMBER_TYPES.includes(type)) return ["=", "!=", ">", "<", ">=", "<="]
	if (type === "Select") return ["=", "!=", "in", "not in", "is set", "is not set"]
	return ["=", "!=", "like", "not like", "in", "not in", "is set", "is not set"]
}

function choices(fieldname: string): { label: string; value: any }[] | null {
	const field = fieldOf(fieldname)
	if (field?.fieldtype === "Check")
		return [
			{ label: "Yes", value: 1 },
			{ label: "No", value: 0 },
		]
	if (field?.fieldtype === "Select")
		return (field.options || "")
			.split("\n")
			.filter(Boolean)
			.map((o) => ({ label: o, value: o }))
	return null
}

function setField(rule: Rule, fieldname: string) {
	rule.field = fieldname
	rule.op = operators(fieldname)[0]!
	rule.value = fieldOf(fieldname)?.fieldtype === "Check" ? 1 : ""
	rule.value2 = ""
}

function addRule() {
	rules.value.push({ field: "", op: "=", value: "" })
}

function toRule([field, op, value]: Filter): Rule {
	if (op === "is") return { field, op: value === "set" ? "is set" : "is not set", value: "" }
	if (op === "between" && Array.isArray(value)) return { field, op, value: value[0], value2: value[1] }
	if (op === "like" || op === "not like") return { field, op, value: String(value).replace(/^%|%$/g, "") }
	if (LIST_OPS.includes(op)) return { field, op, value: (Array.isArray(value) ? value : String(value).split(",")).join(", ") }
	return { field, op, value }
}

function toFilter(rule: Rule): Filter | null {
	if (!rule.field) return null
	if (NO_VALUE_OPS.includes(rule.op)) return [rule.field, "is", rule.op === "is set" ? "set" : "not set"]
	if (rule.value === "" || rule.value === null || rule.value === undefined) return null
	if (LIST_OPS.includes(rule.op)) {
		const values = String(rule.value)
			.split(",")
			.map((v) => v.trim())
			.filter(Boolean)
		return values.length ? [rule.field, rule.op, values] : null
	}
	if (rule.op === "between") return rule.value2 ? [rule.field, "between", [rule.value, rule.value2]] : null
	if (rule.op === "like" || rule.op === "not like") {
		const value = String(rule.value)
		return [rule.field, rule.op, value.includes("%") ? value : `%${value}%`]
	}
	return [rule.field, rule.op, rule.value]
}

function apply() {
	emit(
		"update:modelValue",
		rules.value.map(toFilter).filter((f): f is Filter => !!f)
	)
	open.value = false
}

function clear() {
	rules.value = []
	apply()
}
</script>
