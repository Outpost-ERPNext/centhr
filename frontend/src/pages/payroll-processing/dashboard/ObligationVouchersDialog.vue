<template>
	<Dialog :open="!!obligation && !!kind" :size="kind === 'requests' ? '3xl' : '2xl'" @update:open="(value: boolean) => !value && $emit('close')">
		<template #title>
			<div class="pr-2">
				<div class="flex flex-wrap items-center gap-2">
					<h3 class="text-[16px] font-semibold leading-5 text-ch-ink">{{ TITLES[kind || "accruals"] }} — {{ obligation?.obligation_name }}</h3>
					<span class="rounded-full bg-ch-green-bg px-2 py-0.5 text-[11.5px] font-medium text-ch-green-ink">{{ count }} {{ count === 1 ? "record" : "records" }}</span>
				</div>
				<p class="mt-1 text-[12.5px] font-normal text-ch-ink-3">
					{{ kind === "requests" ? "What Accounts was asked to pay for this obligation" : "General Ledger linked vouchers for this statutory obligation" }}
				</p>
			</div>
		</template>

		<div v-if="obligation && kind === 'requests'" class="flex max-h-[50vh] flex-col gap-2 overflow-y-auto text-[13px]">
			<div v-for="request in obligation.requests" :key="request.name" class="rounded-4 border border-ch-line px-3 py-2">
				<PaymentRequestLine :request="request" @changed="$emit('changed')" />
			</div>
		</div>
		<div v-else-if="obligation" class="flex flex-col gap-3 text-[13px]">
			<div class="relative w-72 max-w-full">
				<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
				<input
					v-model="search"
					type="search"
					placeholder="Search by voucher number or date…"
					aria-label="Search vouchers"
					class="h-8 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
				/>
			</div>
			<div class="max-h-[45vh] overflow-auto rounded-4 border border-ch-line">
				<table class="w-full text-left">
					<thead class="sticky top-0 bg-ch-subtle text-ch-ink-2">
						<tr>
							<th class="w-12 px-3 py-2 text-center font-medium">#</th>
							<th class="px-3 py-2 font-medium">Voucher number</th>
							<th class="px-3 py-2 font-medium">Voucher type</th>
							<th class="px-3 py-2 text-right font-medium">Amount</th>
							<th class="px-3 py-2 text-right font-medium">Posting date</th>
						</tr>
					</thead>
					<tbody>
						<tr v-for="(voucher, index) in shown" :key="`${voucher.voucher_no} ${voucher.date}`" class="border-t border-ch-line">
							<td class="px-3 py-2 text-center tabular-nums text-ch-ink-3">{{ index + 1 }}</td>
							<td class="px-3 py-2">
								<a :href="voucherRoute(voucher)" target="_blank" class="font-medium text-ch-blue-ink underline underline-offset-2">{{ voucher.voucher_no }}</a>
							</td>
							<td class="px-3 py-2 text-ch-ink-2">{{ voucher.voucher_type }}</td>
							<td class="px-3 py-2 text-right tabular-nums text-ch-ink">{{ formatCurrency(voucher.amount, obligation.currency, true) }}</td>
							<td class="whitespace-nowrap px-3 py-2 text-right font-medium tabular-nums text-ch-ink">{{ formatDate(voucher.date) }}</td>
						</tr>
						<tr v-if="!shown.length">
							<td colspan="5" class="px-3 py-8 text-center text-ch-ink-3">No voucher matches the search</td>
						</tr>
					</tbody>
				</table>
			</div>
		</div>

		<template #actions>
			<div class="flex items-center justify-between gap-2 text-[13px]">
				<span class="text-ch-ink-3">{{ kind === "requests" ? "" : `Showing ${shown.length} of ${vouchers.length} entries` }}</span>
				<Button label="Close" @click="$emit('close')" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Button, Dialog } from "frappe-ui"
import { voucherRoute, type Obligation, type Voucher, type VoucherList } from "@/data/payrollDashboard"
import { formatCurrency, formatDate } from "@/utils/format"
import PaymentRequestLine from "../PaymentRequestLine.vue"

/** The vouchers that accrued or paid an obligation in the period, or the requests to pay it. */
const props = defineProps<{ obligation: Obligation | null; kind: VoucherList | null }>()
defineEmits<{ close: []; changed: [] }>()

const TITLES: Record<VoucherList, string> = {
	accruals: "Accrual Journal Entries",
	payments: "Payment Remittance Vouchers",
	requests: "Payment Requests",
}

const search = ref("")
watch(
	() => [props.obligation?.name, props.kind],
	() => (search.value = "")
)

const vouchers = computed<Voucher[]>(() => {
	if (!props.obligation || !props.kind || props.kind === "requests") return []
	return props.obligation[props.kind]
})
const count = computed(() => (props.kind === "requests" ? props.obligation?.requests.length || 0 : vouchers.value.length))

/** A voucher holds the search text in its number, its type or its date as shown or stored. */
const shown = computed(() => {
	const term = search.value.trim().toLowerCase()
	if (!term) return vouchers.value
	return vouchers.value.filter((v) => [v.voucher_no, v.voucher_type, v.date, formatDate(v.date)].some((value) => String(value || "").toLowerCase().includes(term)))
})
</script>
