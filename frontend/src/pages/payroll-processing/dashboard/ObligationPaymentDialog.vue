<template>
	<Dialog :open="!!obligation" :title="`Request payment: ${obligation?.obligation_name || ''}`" @update:open="(value: boolean) => !value && $emit('close')">
		<div v-if="obligation" class="flex flex-col gap-3 text-[13px]">
			<p class="text-ch-ink-2">
				Sends a Payment Request Form to Accounts. Once it is approved, the draft bank entry that pays the obligation from its liability
				account is made for Accounts to submit.
			</p>
			<dl class="grid grid-cols-3 gap-2">
				<div v-for="item in figures" :key="item.label" class="rounded-4 border border-ch-line px-3 py-2">
					<dt class="text-[11.5px] uppercase tracking-wide text-ch-ink-3">{{ item.label }}</dt>
					<dd class="truncate font-semibold tabular-nums" :class="item.warn ? 'text-ch-amber-ink' : 'text-ch-ink'">{{ money(item.value) }}</dd>
				</div>
			</dl>
			<FormControl v-model="amount" type="number" label="Amount" :min="0" />
			<LinkField v-model="account" doctype="Account" label="Pay from" required size="md" :filters="accountFilters" />
			<FormControl
				v-model="reference"
				label="Payment reference"
				placeholder="Challan or remittance number"
				description="Optional. It becomes the reference number of the bank entry."
			/>
			<p class="text-ch-ink-3">
				The bank entry debits {{ obligation.liability_account }} and credits the account chosen above, for the amount accrued in
				{{ cycleLabel(period.from, period.to) }}.
			</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="$emit('close')" />
				<Button variant="solid" icon-left="lucide-send" label="Request payment" :disabled="!account || !(Number(amount) > 0)" :loading="saving" @click="request" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog, FormControl, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import { cycleLabel } from "@/data/payroll"
import { requestObligationPayment, type Obligation, type Scope } from "@/data/payrollDashboard"
import { formatCurrency } from "@/utils/format"

/** Asks Accounts to remit what an obligation still owes for the period. */
const props = defineProps<{ obligation: Obligation | null; /** The dates the amount accrued in. */ period: Scope }>()
const emit = defineEmits<{ close: []; requested: [] }>()

const amount = ref<string | number>("")
const account = ref<string | null>(null)
const reference = ref("")
const saving = ref(false)

// Starts from what is outstanding and the account the obligation is usually paid from
watch(
	() => props.obligation,
	(obligation) => {
		if (!obligation) return
		amount.value = obligation.balance
		account.value = obligation.payment_account
		reference.value = ""
	}
)

const money = (value: number) => formatCurrency(value, props.obligation?.currency)
const figures = computed(() => [
	{ label: "Payable", value: props.obligation!.payable },
	{ label: "Remitted", value: props.obligation!.remitted },
	{ label: "Outstanding", value: props.obligation!.balance, warn: true },
])
const accountFilters = computed(() => ({ company: props.obligation?.company, is_group: 0, account_type: ["in", ["Bank", "Cash"]] }))

async function request() {
	saving.value = true
	try {
		const name = await requestObligationPayment(props.obligation!.name, Number(amount.value), account.value, reference.value.trim(), props.period)
		toast.success(`Payment request ${name} sent to Accounts`)
		emit("requested")
		emit("close")
	} finally {
		saving.value = false
	}
}
</script>
