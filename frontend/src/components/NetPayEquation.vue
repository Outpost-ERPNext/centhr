<template>
	<div class="flex flex-wrap items-center gap-2">
		<template v-for="item in parts" :key="item.label">
			<span v-if="item.sign" class="text-[15px] text-ch-ink-3" aria-hidden="true">{{ item.sign }}</span>
			<div class="rounded-4 border px-3 py-1.5" :class="item.tone ? `border-transparent bg-ch-${item.tone}-bg text-ch-${item.tone}-ink` : 'border-ch-line text-ch-ink'">
				<div class="text-[10.5px] font-medium uppercase tracking-wide" :class="item.tone ? '' : 'text-ch-ink-3'">{{ item.label }}</div>
				<div class="text-[14px] font-semibold tabular-nums">{{ formatCurrency(item.value, currency) }}</div>
			</div>
		</template>
	</div>
</template>

<script setup lang="ts">
import { computed } from "vue"
import { formatCurrency } from "@/utils/format"
import type { Tone } from "@/utils/status"

/** How a salary slip's net pay comes about: gross pay less total deductions. */
const props = defineProps<{ grossPay: number; totalDeduction: number; netPay: number; currency?: string | null }>()

const parts = computed<{ label: string; value: number; sign?: string; tone?: Tone }[]>(() => [
	{ label: "Gross pay", value: props.grossPay },
	{ label: "Total deductions", value: props.totalDeduction, sign: "−" },
	{ label: "Net payable", value: props.netPay, sign: "=", tone: props.netPay > 0 ? "green" : "red" },
])
</script>
