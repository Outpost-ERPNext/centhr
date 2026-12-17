<template>
	<Dialog :open="!!obligation" size="4xl" @update:open="(value: boolean) => !value && $emit('close')">
		<template #title>
			<div class="flex items-start gap-2.5 pr-2">
				<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-ch-blue-bg text-ch-blue-ink" aria-hidden="true"><span class="lucide-credit-card size-4" /></span>
				<div class="min-w-0">
					<div class="flex flex-wrap items-center gap-2">
						<h3 class="text-[16px] font-semibold leading-5 text-ch-ink">Request Compliance Payment</h3>
						<span class="rounded-full bg-ch-green-bg px-2 py-0.5 text-[11.5px] font-medium text-ch-green-ink">{{ obligation?.obligation_name }} remittance</span>
					</div>
					<p class="mt-1 text-[12.5px] font-normal text-ch-ink-3">
						Period: <b class="font-medium text-ch-ink">{{ periodText }}</b>
					</p>
				</div>
			</div>
		</template>

		<div v-if="obligation" class="flex flex-col gap-3 text-[13px]">
			<dl class="grid grid-cols-2 gap-2 sm:grid-cols-4">
				<div v-for="item in figures" :key="item.label" class="rounded-4 border px-3 py-2 text-center" :class="item.box || 'border-ch-line'">
					<dt class="text-[11.5px] text-ch-ink-3">{{ item.label }}</dt>
					<dd class="truncate text-[15px] font-semibold tabular-nums" :class="item.tone">{{ money(item.value) }}</dd>
				</div>
			</dl>

			<div class="grid grid-cols-1 gap-3 sm:grid-cols-[2fr_3fr]">
				<div>
					<FormControl v-if="bySchedule" :model-value="scheduleAmount.toFixed(2)" label="Payment Amount" required readonly />
					<FormControl v-else v-model="amount" type="number" label="Payment Amount" required :min="0" />
					<button v-if="breakdown?.rows.length" type="button" class="mt-1 text-[12px] text-ch-blue-ink hover:underline" @click="switchMode">
						{{ bySchedule ? "Enter another amount" : "Use the employees' amounts" }}
					</button>
				</div>
				<FormControl v-model="purpose" label="Purpose of Payment" required />
			</div>
			<p v-if="requested > obligation.balance + 0.5" class="rounded-4 bg-ch-amber-bg px-3 py-2 text-ch-amber-ink">
				This is {{ money(requested - obligation.balance) }} more than the remaining balance of the period.
			</p>

			<section v-if="bySchedule && breakdown">
				<div class="mb-2 flex flex-wrap items-center gap-2">
					<h4 class="font-medium text-ch-ink">Select Employees for Remittance</h4>
					<span class="rounded-full bg-ch-amber-bg px-2 py-0.5 text-[11.5px] font-medium text-ch-amber-ink">{{ chosen.size }} of {{ breakdown.rows.length }} selected</span>
					<div class="ml-auto flex items-center gap-2">
						<Button size="sm" :label="allShown ? 'Deselect All' : 'Select All'" :disabled="!shownRows.length" @click="setShown(!allShown)" />
						<div class="relative w-48">
							<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
							<input
								v-model="filter"
								type="search"
								placeholder="Filter employee…"
								aria-label="Filter employees"
								class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
							/>
						</div>
					</div>
				</div>
				<div class="max-h-[34vh] overflow-auto rounded-4 border border-ch-line">
					<table class="w-full text-left">
						<thead class="sticky top-0 z-[1] bg-ch-subtle text-ch-ink-2">
							<tr>
								<th class="w-10 px-3 py-2"><Checkbox :model-value="allShown" aria-label="Select all employees" @update:model-value="setShown(!allShown)" /></th>
								<th class="px-2 py-2 font-medium">Emp ID</th>
								<th class="px-2 py-2 font-medium">Employee name</th>
								<th class="px-2 py-2 font-medium">Department</th>
								<th class="px-3 py-2 text-right font-medium">Amount</th>
							</tr>
						</thead>
						<tbody>
							<tr v-if="breakdown.difference > 0" class="cursor-pointer border-t border-ch-line" :class="{ 'bg-ch-blue-bg': unallocated }" @click="unallocated = !unallocated">
								<td class="px-3 py-1.5" @click.stop><Checkbox v-model="unallocated" aria-label="Include the unallocated amount" /></td>
								<td class="px-2 py-1.5 text-ch-ink-3">—</td>
								<td class="px-2 py-1.5 text-ch-ink">Unallocated</td>
								<td class="px-2 py-1.5 text-ch-ink-3">Booked without a salary slip</td>
								<td class="px-3 py-1.5 text-right font-medium tabular-nums text-ch-green-ink">{{ money(breakdown.difference) }}</td>
							</tr>
							<tr
								v-for="row in shownRows"
								:key="row.employee"
								class="cursor-pointer border-t border-ch-line"
								:class="{ 'bg-ch-blue-bg': chosen.has(row.employee) }"
								@click="tick(row.employee, !chosen.has(row.employee))"
							>
								<td class="px-3 py-1.5" @click.stop>
									<Checkbox :model-value="chosen.has(row.employee)" :aria-label="`Select ${row.employee_name}`" @update:model-value="(value) => tick(row.employee, !!value)" />
								</td>
								<td class="whitespace-nowrap px-2 py-1.5 font-medium text-ch-blue-ink">{{ row.employee }}</td>
								<td class="px-2 py-1.5 text-ch-ink">{{ row.employee_name }}</td>
								<td class="px-2 py-1.5 text-ch-ink-2">{{ row.department }}</td>
								<td class="whitespace-nowrap px-3 py-1.5 text-right font-medium tabular-nums text-ch-green-ink">{{ money(row.amount) }}</td>
							</tr>
							<tr v-if="!shownRows.length">
								<td colspan="5" class="px-3 py-6 text-center text-ch-ink-3">No employee matches the filter</td>
							</tr>
						</tbody>
					</table>
				</div>
			</section>
			<p v-else-if="loadingBreakdown" class="rounded-4 border border-ch-line px-3 py-6 text-center text-ch-ink-3">Loading the employees…</p>
			<p v-else-if="!breakdown?.rows.length" class="rounded-4 border border-ch-line px-3 py-4 text-center text-ch-ink-3">No salary slip of the period carries this obligation. It is requested as a direct remittance.</p>

			<div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
				<LinkField v-model="account" doctype="Account" label="Pay from" required size="md" :filters="accountFilters" />
				<FormControl v-model="reference" label="Payment reference" placeholder="Optional challan or remittance number" />
			</div>
		</div>

		<template #actions>
			<div class="flex flex-wrap items-center justify-between gap-2 text-[13px]">
				<span class="text-ch-ink-3">
					<template v-if="bySchedule">Selected: <b class="font-medium text-ch-ink">{{ chosen.size }}</b> of {{ breakdown?.rows.length }} employees</template>
					<template v-else-if="!loadingBreakdown">Direct remittance</template>
				</span>
				<div class="flex gap-2">
					<Button label="Cancel" :disabled="saving" @click="$emit('close')" />
					<Button variant="solid" label="Submit Payment Request" :disabled="loadingBreakdown || !account || !purpose.trim() || !(requested > 0)" :tooltip="account ? undefined : 'Choose the account to pay from'" :loading="saving" @click="request" />
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Checkbox, Dialog, FormControl, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import { getObligationBreakdown, requestObligationPayment, type Obligation, type ObligationBreakdown, type Scope } from "@/data/payrollDashboard"
import { formatCurrency, formatDate } from "@/utils/format"

/** Asks Accounts to remit what an obligation still owes for the period, by employee when its salary slips say who. */
const props = defineProps<{ obligation: Obligation | null; /** The dates the amount accrued in. */ period: Scope }>()
const emit = defineEmits<{ close: []; requested: [] }>()

const amount = ref<string | number>("")
const account = ref<string | null>(null)
const reference = ref("")
const purpose = ref("")
const saving = ref(false)

// The employees whose share is paid; all of them to start with
const breakdown = ref<ObligationBreakdown | null>(null)
const loadingBreakdown = ref(false)
const bySchedule = ref(false)
const chosen = ref(new Set<string>())
const unallocated = ref(true)
const filter = ref("")

// Starts from what is outstanding and the account the obligation is usually paid from
watch(
	() => props.obligation,
	async (obligation) => {
		breakdown.value = null
		bySchedule.value = false
		if (!obligation) return
		amount.value = obligation.balance
		account.value = obligation.pay_from
		reference.value = ""
		purpose.value = `${obligation.obligation_name} remittance - ${periodText.value}`
		filter.value = ""
		unallocated.value = true
		loadingBreakdown.value = true
		try {
			const result = await getObligationBreakdown(obligation.name, props.period)
			if (props.obligation?.name !== obligation.name) return
			breakdown.value = result
			chosen.value = new Set(result.rows.map((row) => row.employee))
			bySchedule.value = result.rows.length > 0
		} catch {
			// The request can still be made for an amount
		} finally {
			loadingBreakdown.value = false
		}
	}
)

const money = (value: number) => formatCurrency(value, props.obligation?.currency, true)
const periodText = computed(() => `${formatDate(props.period.from)} to ${formatDate(props.period.to)}`)
const figures = computed(() => [
	{ label: "Total Payable", value: props.obligation!.payable, tone: "text-ch-ink" },
	{ label: "Paid to Date", value: props.obligation!.remitted, tone: "text-ch-green-ink" },
	{ label: "Remaining Balance", value: props.obligation!.balance, tone: "text-ch-red-ink" },
	{ label: "Requested Amount", value: requested.value, tone: "text-ch-blue-ink", box: "border-transparent bg-ch-blue-bg" },
])
const accountFilters = computed(() => ({ company: props.obligation?.company, is_group: 0, account_type: ["in", ["Bank", "Cash"]] }))

const shownRows = computed(() => {
	const term = filter.value.trim().toLowerCase()
	const rows = breakdown.value?.rows || []
	return term ? rows.filter((r) => [r.employee, r.employee_name, r.department].some((v) => v?.toLowerCase().includes(term))) : rows
})
function tick(employee: string, value: boolean) {
	const next = new Set(chosen.value)
	if (value) next.add(employee)
	else next.delete(employee)
	chosen.value = next
}
const allShown = computed(() => shownRows.value.length > 0 && shownRows.value.every((row) => chosen.value.has(row.employee)))
/** Ticks or unticks the employees the filter shows. */
function setShown(value: boolean) {
	const next = new Set(chosen.value)
	shownRows.value.forEach((row) => (value ? next.add(row.employee) : next.delete(row.employee)))
	chosen.value = next
}
const includesUnallocated = computed(() => unallocated.value && (breakdown.value?.difference || 0) > 0)
const scheduleAmount = computed(() => {
	const rows = (breakdown.value?.rows || []).filter((row) => chosen.value.has(row.employee))
	const total = rows.reduce((sum, row) => sum + row.amount, 0) + (includesUnallocated.value ? breakdown.value!.difference : 0)
	return Math.round(total * 100) / 100
})
const requested = computed(() => (bySchedule.value ? scheduleAmount.value : Number(amount.value) || 0))

/** From the employees' amounts to one typed in, which starts from the sum, and back. */
function switchMode() {
	if (bySchedule.value) amount.value = scheduleAmount.value
	bySchedule.value = !bySchedule.value
}

async function request() {
	saving.value = true
	try {
		const name = await requestObligationPayment(props.obligation!.name, requested.value, account.value, reference.value.trim(), props.period, {
			purpose: purpose.value.trim(),
			employees: bySchedule.value ? [...chosen.value] : undefined,
			includeUnallocated: bySchedule.value && includesUnallocated.value,
		})
		toast.success(`Payment request ${name} sent to Accounts`)
		emit("requested")
		emit("close")
	} finally {
		saving.value = false
	}
}
</script>
