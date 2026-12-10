<template>
	<Dialog :open="!!obligation" :title="`Request payment: ${obligation?.obligation_name || ''}`" size="2xl" @update:open="(value: boolean) => !value && $emit('close')">
		<div v-if="obligation" class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Sends a Payment Request Form to Accounts. Once it is approved, the draft bank entry that pays the obligation from its liability
				{{ obligation.accounts.length > 1 ? "accounts" : "account" }} is made for Accounts to submit.
			</p>
			<dl class="grid grid-cols-3 gap-2">
				<div v-for="item in figures" :key="item.label" class="rounded-4 border border-ch-line px-3 py-2">
					<dt class="text-[11.5px] uppercase tracking-wide text-ch-ink-3">{{ item.label }}</dt>
					<dd class="truncate font-semibold tabular-nums" :class="item.warn ? 'text-ch-amber-ink' : 'text-ch-ink'">{{ money(item.value) }}</dd>
				</div>
			</dl>

			<FormControl v-model="purpose" label="Purpose" :placeholder="defaultPurpose" description="Leave empty for the usual text." />

			<section class="rounded-4 border border-ch-line">
				<label class="flex items-center gap-2 px-3 py-2 font-medium text-ch-ink">
					<Checkbox v-model="bySchedule" :disabled="!breakdown?.rows.length" />
					Pay by employee schedule
					<span v-if="loadingBreakdown" class="ml-auto text-[12px] font-normal text-ch-ink-3">Loading…</span>
					<span v-else-if="breakdown && !breakdown.rows.length" class="ml-auto text-[12px] font-normal text-ch-ink-3">No salary slip of the period carries it</span>
					<span v-else-if="bySchedule" class="ml-auto text-[12px] font-normal text-ch-ink-3">{{ chosen.size }} of {{ breakdown?.rows.length }} employees</span>
				</label>
				<template v-if="bySchedule && breakdown">
					<div class="flex flex-wrap items-center gap-2 border-t border-ch-line px-3 py-2">
						<div class="relative w-56">
							<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
							<input
								v-model="filter"
								type="search"
								placeholder="Filter employees"
								aria-label="Filter employees"
								class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
							/>
						</div>
						<Button size="sm" label="Select all" @click="setShown(true)" />
						<Button size="sm" label="Deselect all" @click="setShown(false)" />
					</div>
					<div class="max-h-64 overflow-auto border-t border-ch-line">
						<label v-for="row in shownRows" :key="row.employee" class="flex items-center gap-2 border-b border-ch-line px-3 py-1.5 last:border-b-0">
							<Checkbox :model-value="chosen.has(row.employee)" @update:model-value="(value: boolean) => tick(row.employee, value)" />
							<span class="min-w-0 flex-1">
								<span class="block truncate text-ch-ink">{{ row.employee_name }}</span>
								<span class="block truncate text-[12px] text-ch-ink-3">{{ [row.employee, row.department].filter(Boolean).join(" · ") }}</span>
							</span>
							<span class="tabular-nums text-ch-ink">{{ money(row.amount) }}</span>
						</label>
						<p v-if="!shownRows.length" class="px-3 py-3 text-ch-ink-3">No employee matches the filter</p>
					</div>
					<label v-if="breakdown.difference > 0" class="flex items-center gap-2 border-t border-ch-line px-3 py-1.5">
						<Checkbox v-model="unallocated" />
						<span class="min-w-0 flex-1 text-ch-ink">
							Unallocated
							<span class="block text-[12px] text-ch-ink-3">Booked to the liability accounts without a salary slip</span>
						</span>
						<span class="tabular-nums text-ch-ink">{{ money(breakdown.difference) }}</span>
					</label>
				</template>
			</section>

			<FormControl v-if="!bySchedule" v-model="amount" type="number" label="Amount" :min="0" />
			<div v-else class="flex items-center justify-between rounded-4 bg-ch-subtle px-3 py-2">
				<span class="text-ch-ink-2">Amount, from the employees ticked</span>
				<span class="font-semibold tabular-nums text-ch-ink">{{ money(scheduleAmount) }}</span>
			</div>
			<p v-if="requested > obligation.balance + 0.5" class="rounded-4 bg-ch-amber-bg px-3 py-2 text-ch-amber-ink">
				This is more than the {{ money(obligation.balance) }} still outstanding for the period.
			</p>

			<LinkField v-model="account" doctype="Account" label="Pay from" required size="md" :filters="accountFilters" />
			<FormControl
				v-model="reference"
				label="Payment reference"
				placeholder="Challan or remittance number"
				description="Optional. It becomes the reference number of the bank entry."
			/>
			<p class="text-ch-ink-3">
				The bank entry debits {{ obligation.accounts.join(", ") }} and credits the account chosen above, for the amount accrued in
				{{ cycleLabel(period.from, period.to) }}.
			</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="$emit('close')" />
				<Button variant="solid" icon-left="lucide-send" label="Request payment" :disabled="!account || !(requested > 0)" :loading="saving" @click="request" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Checkbox, Dialog, FormControl, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import { cycleLabel } from "@/data/payroll"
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
		account.value = obligation.payment_account
		reference.value = ""
		purpose.value = ""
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

const money = (value: number) => formatCurrency(value, props.obligation?.currency)
const figures = computed(() => [
	{ label: "Payable", value: props.obligation!.payable },
	{ label: "Remitted", value: props.obligation!.remitted },
	{ label: "Outstanding", value: props.obligation!.balance, warn: true },
])
const defaultPurpose = computed(
	() => `Remittance of ${props.obligation?.obligation_name || ""}, accrued ${formatDate(props.period.from)} to ${formatDate(props.period.to)}`
)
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
