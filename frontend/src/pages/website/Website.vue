<template>
	<PageHeader :crumbs="[{ label: 'Website' }]">
		<template #actions>
			<Button icon-left="lucide-globe" label="Open website" @click="openUrl('/')" />
		</template>
	</PageHeader>

	<div class="flex-1 overflow-y-auto">
		<div class="mx-auto flex max-w-[1100px] flex-col gap-6 p-4 sm:p-5">
			<div>
				<h1 class="text-[18px] font-semibold tracking-[-0.01em] text-ch-ink">Web forms</h1>
				<p class="mt-0.5 text-[13px] text-ch-ink-3">
					CentHR's forms, where employees submit records without opening Desk.
				</p>
			</div>

			<p v-if="loading" class="py-10 text-center text-[13px] text-ch-ink-3">Loading web forms…</p>
			<p v-else-if="!forms.length" class="py-10 text-center text-[13px] text-ch-ink-3">No web forms are published.</p>

			<section v-else>
				<div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
					<div
						v-for="form in forms"
						:key="form.name"
						class="group flex cursor-pointer flex-col gap-2 rounded-5 border border-ch-line bg-ch-surface p-4 hover:bg-ch-hover"
						role="link"
						tabindex="0"
						@click="openUrl(form.url)"
						@keydown.enter="openUrl(form.url)"
					>
						<div class="flex items-start gap-3">
							<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-ch-subtle text-ch-ink-2">
								<span class="lucide-file-text size-4" />
							</span>
							<div class="min-w-0 flex-1">
								<div class="truncate text-[13.5px] font-medium text-ch-ink">{{ form.title }}</div>
								<div class="truncate text-[12.5px] text-ch-ink-3">{{ form.url }}</div>
							</div>
							<span class="lucide-external-link size-3.5 shrink-0 text-ch-ink-3 opacity-0 transition-opacity group-hover:opacity-100" />
						</div>
						<p v-if="form.description" class="line-clamp-2 text-[12.5px] text-ch-ink-3">{{ form.description }}</p>
						<div class="mt-auto flex items-center gap-2 pt-1">
							<StatusBadge
								:tone="form.login_required ? 'blue' : 'green'"
								:status="form.login_required ? 'Login required' : 'Public'"
							/>
							<button
								class="ml-auto flex items-center gap-1 rounded-3 px-1.5 py-0.5 text-[12.5px] text-ch-ink-3 hover:bg-ch-subtle hover:text-ch-ink"
								:aria-label="`Copy link to ${form.title}`"
								@click.stop="copyLink(form)"
							>
								<span class="size-3.5" :class="copied === form.name ? 'lucide-check' : 'lucide-link'" />
								{{ copied === form.name ? "Copied" : "Copy link" }}
							</button>
						</div>
					</div>
				</div>
			</section>
		</div>
	</div>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue"
import { Button, toast } from "frappe-ui"
import PageHeader from "@/components/layout/PageHeader.vue"
import StatusBadge from "@/components/StatusBadge.vue"
import { api } from "@/data/api"

interface WebForm {
	name: string
	title: string
	route: string
	url: string
	description: string
	login_required: 0 | 1
}

const forms = ref<WebForm[]>([])
const loading = ref(true)
const copied = ref<string | null>(null)

function openUrl(url: string) {
	window.open(url, "_blank", "noopener")
}

async function copyLink(form: WebForm) {
	try {
		await navigator.clipboard.writeText(new URL(form.url, window.location.origin).href)
		copied.value = form.name
		setTimeout(() => copied.value === form.name && (copied.value = null), 1500)
	} catch {
		toast.error("Could not copy the link")
	}
}

onMounted(async () => {
	try {
		forms.value = await api<WebForm[]>("centhr.api.website.get_web_forms")
	} catch {
		// Shown by the api helper
	} finally {
		loading.value = false
	}
})
</script>
