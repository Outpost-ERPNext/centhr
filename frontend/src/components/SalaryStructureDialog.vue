<template>
	<Dialog v-model:open="open" :title="current ? 'Change salary structure' : 'Assign salary structure'">
		<div class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				{{ employee?.employee_name }} ({{ employee?.name }}) gets a new salary structure assignment from the date below. Earlier assignments are
				kept, so the pay history stays as it was.
			</p>
			<dl v-if="current" class="grid grid-cols-3 gap-2 rounded-4 border border-ch-line px-3 py-2">
				<div>
					<dt class="text-[11px] uppercase tracking-wide text-ch-ink-3">Now</dt>
					<dd class="truncate font-medium text-ch-ink" :title="current.salary_structure || ''">{{ current.salary_structure }}</dd>
				</div>
				<div>
					<dt class="text-[11px] uppercase tracking-wide text-ch-ink-3">Base</dt>
					<dd class="font-medium tabular-nums text-ch-ink">{{ formatCurrency(current.base, current.currency) }}</dd>
				</div>
				<div>
					<dt class="text-[11px] uppercase tracking-wide text-ch-ink-3">Since</dt>
					<dd class="font-medium text-ch-ink">{{ formatDateShort(current.effective_from) }}</dd>
				</div>
			</dl>

			<FormControl v-model="structure" type="select" label="Salary structure" :options="structureOptions" />
			<DatePicker v-model="fromDate" label="From" :format="pickerDateFormat()" size="md" />
			<FormControl v-model="base" type="number" label="Base" :min="0" />
			<div v-if="current?.base" class="flex flex-wrap items-center gap-1.5">
				<Button v-for="percent in RAISES" :key="percent" size="sm" :label="`+${percent}%`" @click="raise(percent)" />
				<Button size="sm" variant="ghost" label="Reset" @click="base = current.base || 0" />
				<span v-if="delta" class="ml-auto font-medium tabular-nums" :class="delta.amount >= 0 ? 'text-ch-green-ink' : 'text-ch-red-ink'">
					{{ delta.amount >= 0 ? "+" : "" }}{{ formatCurrency(delta.amount, current.currency) }} ({{ delta.percent }}%)
				</span>
			</div>
			<p class="text-ch-ink-3">For someone who joins later, the assignment starts on the joining date.</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" :label="current ? 'Save change' : 'Assign'" :disabled="!complete" :loading="saving" @click="save" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, DatePicker, Dialog, FormControl, toast } from "frappe-ui"
import { assignSalaryStructure, getAssignableStructures, type AssignableStructure } from "@/data/payrollDashboard"
import { formatCurrency, formatDateShort, pickerDateFormat, today } from "@/utils/format"

/** The employee and, when they have one, their current structure, base and its date. */
export interface StructureEmployee {
	name: string
	employee_name: string
	company: string
	assignment?: string | null
	salary_structure?: string | null
	base?: number | null
	currency?: string | null
	effective_from?: string | null
}

/** Assign a salary structure to one employee, or change their structure or base (a raise), from a date. */
const props = defineProps<{ employee: StructureEmployee | null; defaultDate?: string }>()
const emit = defineEmits<{ saved: [assignment: string] }>()
const open = defineModel<boolean>("open", { default: false })

const RAISES = [5, 10, 15, 20, 25]

const structures = ref<AssignableStructure[]>([])
const structure = ref("")
const fromDate = ref("")
const base = ref<number | string>(0)
const saving = ref(false)

const current = computed(() => (props.employee?.assignment ? props.employee : null))

// The dialog may be reopened on another employee before a slow answer comes back
let requestId = 0
watch(open, async (value) => {
	if (!value || !props.employee) return
	const id = ++requestId
	fromDate.value = props.defaultDate || today()
	base.value = current.value?.base || 0
	structure.value = ""
	structures.value = []
	const found = await getAssignableStructures(props.employee.company)
	if (id !== requestId || !open.value) return
	structures.value = found
	const keep = found.find((s) => s.name === props.employee?.salary_structure)
	structure.value = keep?.name || found[0]?.name || ""
})

const structureOptions = computed(() => [
	...(structures.value.length ? [] : [{ label: "No active salary structure", value: "" }]),
	...structures.value.map((s) => ({ label: s.name, value: s.name })),
])

const delta = computed(() => {
	const before = current.value?.base || 0
	const amount = Number(base.value) - before
	if (!before || !amount) return null
	return { amount, percent: Math.round((amount / before) * 1000) / 10 }
})

const complete = computed(() => !!(structure.value && fromDate.value && Number(base.value) >= 0 && base.value !== ""))

function raise(percent: number) {
	base.value = Math.round((current.value?.base || 0) * (1 + percent / 100) * 100) / 100
}

async function save() {
	saving.value = true
	try {
		const name = await assignSalaryStructure(props.employee!.name, structure.value, fromDate.value, Number(base.value))
		toast.success(`Salary structure assignment ${name} submitted`)
		open.value = false
		emit("saved", name)
	} finally {
		saving.value = false
	}
}
</script>
