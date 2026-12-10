<template>
	<Dialog v-model:open="open" :title="`Change structure or base of ${employees.length} employees`" size="lg">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Each employee gets a new salary structure assignment from the date below, starting from their current one. Earlier assignments are kept.
				Employees without a salary structure are skipped; assign theirs one by one.
			</p>
			<div class="flex flex-wrap gap-1">
				<span v-for="row in employees.slice(0, PREVIEW)" :key="row.name" class="rounded-full bg-ch-subtle px-2 py-0.5 text-[12px] text-ch-ink-2">
					{{ row.employee_name }}
				</span>
				<span v-if="employees.length > PREVIEW" class="px-1 text-[12px] text-ch-ink-3">and {{ employees.length - PREVIEW }} more</span>
			</div>

			<FormControl v-model="structure" type="select" label="Salary structure" :options="structureOptions" />
			<div class="flex flex-col gap-1.5">
				<span class="text-[12px] text-ch-ink-2">Base</span>
				<SegmentedTabs v-model="mode" :tabs="MODES" />
			</div>
			<FormControl v-if="mode !== 'keep'" v-model="value" type="number" :label="VALUE_LABELS[mode]" />
			<DatePicker v-model="fromDate" label="From" :format="pickerDateFormat()" size="md" />
			<p v-if="structure === '' && mode === 'keep'" class="text-ch-ink-3">Choose a new structure, a change of base, or both.</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" :label="`Revise ${employees.length}`" :disabled="!complete" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, DatePicker, Dialog, FormControl, toast } from "frappe-ui"
import SegmentedTabs from "@/components/SegmentedTabs.vue"
import { getAssignableStructures, reviseSalaryStructures, type AssignableStructure, type BaseMode } from "@/data/payrollDashboard"
import { pickerDateFormat, today } from "@/utils/format"

/**
 * A new structure, a raise, or both, for several employees at once: each keeps their own base unless it
 * is raised by a percentage, raised by an amount or set to one figure.
 */
const props = defineProps<{ employees: { name: string; employee_name: string; company: string }[]; defaultDate?: string }>()
const emit = defineEmits<{ saved: [] }>()
const open = defineModel<boolean>("open", { default: false })

const PREVIEW = 12
const MODES: { label: string; value: BaseMode }[] = [
	{ label: "Keep", value: "keep" },
	{ label: "Raise by %", value: "percent" },
	{ label: "Raise by amount", value: "flat" },
	{ label: "Set to", value: "fixed" },
]
const VALUE_LABELS: Record<BaseMode, string> = { keep: "", percent: "Percent", flat: "Amount", fixed: "New base" }

const structures = ref<AssignableStructure[]>([])
const structure = ref("")
const mode = ref<BaseMode>("keep")
const value = ref<number | string>("")
const fromDate = ref("")
const saving = ref(false)

watch(open, async (isOpen) => {
	if (!isOpen) return
	structure.value = ""
	mode.value = "keep"
	value.value = ""
	fromDate.value = props.defaultDate || today()
	// A structure belongs to one company, so one is offered only when every employee is of the same
	const companies = new Set(props.employees.map((e) => e.company))
	structures.value = companies.size === 1 ? await getAssignableStructures([...companies][0]) : []
})

const structureOptions = computed(() => [
	{ label: "Keep each one's structure", value: "" },
	...structures.value.map((s) => ({ label: s.name, value: s.name })),
])

const complete = computed(() => {
	if (!fromDate.value || !props.employees.length) return false
	if (mode.value === "keep") return !!structure.value
	return value.value !== "" && !Number.isNaN(Number(value.value))
})

async function save() {
	saving.value = true
	try {
		const result = await reviseSalaryStructures(
			props.employees.map((e) => e.name),
			fromDate.value,
			structure.value || null,
			mode.value,
			Number(value.value) || 0
		)
		const skipped = result.failed.length ? `; ${result.failed.length} skipped: ${result.failed[0].name} — ${result.failed[0].error}` : ""
		;(result.failed.length ? toast.warning : toast.success)(`${result.done.length} employees revised${skipped}`)
		open.value = false
		emit("saved")
	} finally {
		saving.value = false
	}
}
</script>
