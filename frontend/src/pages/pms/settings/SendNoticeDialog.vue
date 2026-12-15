<template>
	<Dialog v-model:open="open" title="Send a PMS notice" size="md">
		<div class="flex flex-col gap-3 text-[13px]">
			<FormControl v-model="notice" type="select" label="Notice" :options="NOTICES" required />
			<p class="text-ch-ink-3">{{ chosen.to }}</p>
			<div v-if="chosen.quarterly" class="grid grid-cols-2 gap-3">
				<LinkField v-model="fiscalYear" doctype="Fiscal Year" label="Fiscal year" required size="md" />
				<FormControl v-model="quarter" type="select" label="Quarter" :options="Object.keys(QUARTERS)" required />
			</div>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button label="Cancel" @click="open = false" />
				<Button variant="solid" label="Send" :loading="busy" :disabled="chosen.quarterly && !fiscalYear" @click="send" />
			</div>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { computed, ref } from "vue"
import { Button, Dialog, FormControl, toast } from "frappe-ui"
import LinkField from "@/components/fields/LinkField.vue"
import { getCurrentFiscalYear, sendNotice } from "@/data/pms"
import { currentQuarter, QUARTERS } from "@/data/pmsReview"

const NOTICES = [
	{ label: "KPI first reminder", value: "first_reminder", to: "Open KPI Templates, to line managers, HRBPs and HR. Sent by itself from the 2nd to the 5th." },
	{ label: "KPI final reminder", value: "final_reminder", to: "Open KPI Templates, to line managers, HRBPs and HR. Sent by itself from the 6th until the month closes." },
	{ label: "KPI freeze notice", value: "freeze_notice", to: "Tells HR and line managers that the month is closed. Sent by itself the day after the KPI Freeze Day, or on the 16th." },
	{ label: "KPI Results missing", value: "kpi_missing", to: "Tells HR which employees have no submitted KPI Result in the quarter, so get no 360 review.", quarterly: true },
	{ label: "PMS Forms ready", value: "forms_ready", to: "Tells HR which departments have all their KPI Results, so their PMS Form can be created.", quarterly: true },
]

const props = defineProps<{ company: string }>()
const open = defineModel<boolean>("open", { required: true })
const notice = ref(NOTICES[0].value)
const fiscalYear = ref("")
const quarter = ref(currentQuarter())
const busy = ref(false)
const chosen = computed(() => NOTICES.find((n) => n.value === notice.value)!)
getCurrentFiscalYear().then((year) => (fiscalYear.value = year))

async function send() {
	busy.value = true
	try {
		const count = await sendNotice(props.company, notice.value, fiscalYear.value, quarter.value)
		if (count) toast.success(`Sent to ${count} ${count === 1 ? "person" : "people"}`)
		else toast.info("Nobody to tell: there is nothing open, or notices are off for this company")
		open.value = false
	} finally {
		busy.value = false
	}
}
</script>
