<template>
	<section class="rounded-5 border border-ch-line bg-ch-surface">
		<header class="flex flex-wrap items-center gap-x-2 gap-y-2 border-b border-ch-line px-4 py-2.5">
			<span v-if="icon" class="size-4 shrink-0 text-ch-ink-3" :class="icon" aria-hidden="true" />
			<h3 class="text-[14px] font-medium text-ch-ink">{{ title }}</h3>
			<span
				v-if="count !== undefined"
				class="rounded-full px-1.5 text-[11.5px] font-medium tabular-nums"
				:class="count && tone ? `bg-ch-${tone}-bg text-ch-${tone}-ink` : 'bg-ch-subtle text-ch-ink-2'"
			>
				{{ count }}
			</span>
			<span v-if="badge" class="rounded-full bg-ch-green-bg px-2 py-0.5 text-[11.5px] font-medium text-ch-green-ink">{{ badge }}</span>
			<span v-if="hint" class="min-w-0 truncate text-[12.5px] text-ch-ink-3">{{ hint }}</span>
			<div class="ml-auto flex flex-wrap items-center gap-2">
				<div v-if="searchPlaceholder" class="relative w-48">
					<span class="lucide-search pointer-events-none absolute left-2 top-1/2 size-3.5 -translate-y-1/2 text-ch-ink-3" />
					<input
						v-model="search"
						type="search"
						:placeholder="searchPlaceholder"
						:aria-label="searchPlaceholder"
						class="h-7 w-full rounded-3 border-0 bg-ch-subtle pl-7 pr-2 text-[13px] text-ch-ink placeholder:text-ch-ink-4 focus:ring-2 focus:ring-[var(--ch-line-2)]"
					/>
				</div>
				<slot name="actions" />
			</div>
		</header>
		<slot />
	</section>
</template>

<script setup lang="ts">
import type { Tone } from "@/utils/status"

/** A titled card around one table of a dashboard tab, with its count, search box and actions. */
defineProps<{
	title: string
	icon?: string
	/** Shown next to the title; in `tone` when it is above zero. */
	count?: number
	tone?: Tone
	/** A green label next to the title, such as the period. */
	badge?: string
	hint?: string
	/** Shows the search box. */
	searchPlaceholder?: string
}>()
const search = defineModel<string>("search", { default: "" })
</script>
