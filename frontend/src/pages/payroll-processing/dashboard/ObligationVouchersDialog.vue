<template>
	<Dialog :open="!!obligation" :title="`${obligation?.obligation_name || ''}: vouchers and payment requests`" size="3xl" @update:open="(value: boolean) => !value && $emit('close')">
		<div v-if="obligation" class="flex flex-col gap-4 text-[13px]">
			<div class="flex flex-wrap items-center gap-2">
				<div class="relative w-64">
					<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
					<input
						v-model="search"
						type="search"
						placeholder="Search by voucher, type or date"
						aria-label="Search vouchers"
						class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
					/>
				</div>
				<span class="text-ch-ink-3">Showing {{ shownCount }} of {{ totalCount }} vouchers</span>
			</div>

			<section v-for="group in groups" :key="group.title" class="rounded-4 border border-ch-line">
				<h3 class="flex items-center justify-between border-b border-ch-line px-3 py-2 font-medium text-ch-ink">
					{{ group.title }}
					<span class="tabular-nums text-ch-ink-2">{{ formatCurrency(group.total, obligation.currency) }}</span>
				</h3>
				<table v-if="group.vouchers.length" class="w-full text-left">
					<tbody>
						<tr v-for="voucher in group.vouchers" :key="voucher.voucher_no" class="border-t border-ch-line first:border-t-0">
							<td class="px-3 py-1.5">
								<a :href="voucherRoute(voucher)" target="_blank" class="font-medium text-ch-primary hover:underline">{{ voucher.voucher_no }}</a>
								<span v-if="voucher.payroll" class="ml-1.5 rounded-full bg-ch-blue-bg px-1.5 text-[11px] font-medium text-ch-blue-ink" title="An accrual journal of the period's payroll">Payroll</span>
							</td>
							<td class="px-3 py-1.5 text-ch-ink-2">{{ voucher.voucher_type }}</td>
							<td class="px-3 py-1.5 text-ch-ink-2">{{ formatDateShort(voucher.date) }}</td>
							<td class="px-3 py-1.5 text-right tabular-nums">{{ formatCurrency(voucher.amount, obligation.currency) }}</td>
						</tr>
					</tbody>
				</table>
				<p v-else class="px-3 py-3 text-ch-ink-3">{{ search.trim() && group.all.length ? "No voucher matches the search" : group.empty }}</p>
			</section>

			<section class="rounded-4 border border-ch-line">
				<h3 class="border-b border-ch-line px-3 py-2 font-medium text-ch-ink">Payment requests</h3>
				<div v-if="obligation.requests.length" class="flex flex-col gap-2 px-3 py-2">
					<PaymentRequestLine v-for="request in obligation.requests" :key="request.name" :request="request" @changed="$emit('changed')" />
				</div>
				<p v-else class="px-3 py-3 text-ch-ink-3">No payment was requested for this obligation yet</p>
			</section>
		</div>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref, watch } from "vue"
import { Dialog } from "frappe-ui"
import type { Obligation, Voucher } from "@/data/payrollDashboard"
import { formatCurrency, formatDate, formatDateShort } from "@/utils/format"
import PaymentRequestLine from "../PaymentRequestLine.vue"

/** Every voucher that accrued or paid an obligation in the cycle, and the requests to pay it. */
const props = defineProps<{ obligation: Obligation | null }>()
defineEmits<{ close: []; changed: [] }>()

const search = ref("")
watch(
	() => props.obligation?.name,
	() => (search.value = "")
)

/** A voucher holds the search text in its number, its type or its date as shown or stored. */
function matches(voucher: Voucher) {
	const term = search.value.trim().toLowerCase()
	if (!term) return true
	return [voucher.voucher_no, voucher.voucher_type, voucher.date, formatDate(voucher.date), formatDateShort(voucher.date)].some((value) =>
		String(value || "").toLowerCase().includes(term)
	)
}

const groups = computed(() =>
	[
		{ title: "Accrual vouchers", all: props.obligation!.accruals, total: props.obligation!.payable, empty: "Nothing was accrued in this cycle" },
		{ title: "Payment vouchers", all: props.obligation!.payments, total: props.obligation!.remitted, empty: "Nothing was paid in this cycle" },
	].map((group) => ({ ...group, vouchers: group.all.filter(matches) }))
)
const totalCount = computed(() => groups.value.reduce((sum, group) => sum + group.all.length, 0))
const shownCount = computed(() => groups.value.reduce((sum, group) => sum + group.vouchers.length, 0))

/** Desk opens a voucher by the slug of its DocType. */
const voucherRoute = (voucher: Voucher) => `/desk/${voucher.voucher_type.toLowerCase().replace(/ /g, "-")}/${encodeURIComponent(voucher.voucher_no)}`
</script>
