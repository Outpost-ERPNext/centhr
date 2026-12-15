<template>
	<DocPageShell
		doctype="PMS Settings"
		list-label="PMS Settings"
		:page="page"
		:title="page.doc.value.company || page.doc.value.name"
		:read-only-fields="page.isNew ? [] : ['company']"
	>
		<template #actions>
			<DocActions :page="page">
				<Button v-if="!page.isNew && page.canEdit.value" icon-left="lucide-bell" label="Send a notice" @click="noticeOpen = true" />
			</DocActions>
		</template>
		<template #status><span /></template>
		<template v-if="page.isNew" #before-form>
			<p class="text-[13px] text-ch-ink-3">
				Each company has one PMS policy. The two weights must add up to 100. A score range is written as 80-100, or &gt;100 for anything above.
			</p>
		</template>
	</DocPageShell>
	<SendNoticeDialog v-if="!page.isNew" v-model:open="noticeOpen" :company="page.doc.value.company" />
</template>

<script setup lang="ts">
import { ref } from "vue"
import { Button } from "frappe-ui"
import DocActions from "@/components/DocActions.vue"
import SendNoticeDialog from "./SendNoticeDialog.vue"
import DocPageShell from "@/components/DocPageShell.vue"
import { useDocPage } from "@/data/useDocPage"

const props = defineProps<{ name: string | null }>()
const page = useDocPage("PMS Settings", props.name)
const noticeOpen = ref(false)
</script>
