<template>
	<PageHeader :crumbs="[{ label: '360 Feedback' }]" />

	<div class="flex-1 overflow-y-auto">
		<section class="hero relative flex min-h-full overflow-hidden text-white">
			<div class="relative z-[1] grid w-full grid-cols-1 items-center gap-10 px-6 py-10 sm:px-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:px-16">
				<div class="flex flex-col gap-10">
					<img v-if="home?.company_logo" :src="home.company_logo" alt="" class="h-10 max-w-[180px] self-start object-contain" />

					<div class="flex gap-5">
						<!-- The two accent bars run the height of the text -->
						<div class="flex shrink-0 gap-2" aria-hidden="true">
							<span class="w-2 rounded-full bg-gradient-to-b from-[#1e90e0] to-[#2fae5b]" />
							<span class="w-2 rounded-full bg-gradient-to-b from-[#2fae5b] to-[#1e90e0]" />
						</div>
						<div class="flex min-w-0 flex-col gap-5">
							<h1 class="text-[48px] font-bold leading-[1.02] tracking-[-0.02em] sm:text-[64px]">360<br />Feedback</h1>
							<p class="text-[24px] leading-tight text-[#8db4ee] sm:text-[30px]">Peer &amp; Manager Review</p>
							<p class="max-w-[440px] text-[16px] leading-[1.6] text-white/85">
								You've been invited to provide 360° feedback. Your honest and constructive input helps us grow as a team. All responses
								are confidential.
							</p>

							<div class="flex flex-col items-start gap-3 pt-2">
								<button
									type="button"
									class="h-11 rounded-4 bg-[#1b3f8f] px-10 text-[15px] font-semibold text-white shadow-sm transition-colors hover:bg-[#2350ad] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white disabled:cursor-not-allowed disabled:opacity-50"
									:disabled="loading || !next"
									@click="start"
								>
									Start Review
								</button>
								<p v-if="loading" class="text-[13px] text-white/70">Loading your reviews…</p>
								<p v-else-if="next" class="text-[13px] text-white/75">
									Next: {{ next.reviewee_name }}, as {{ next.relationship_type === "Peers" ? "a peer" : "line manager" }}
									<template v-if="pending.length > 1"> · {{ pending.length }} reviews to give</template>
								</p>
								<p v-for="note in notes" :key="note" class="max-w-[440px] rounded-4 bg-white/10 px-3 py-2 text-[13px] text-white/90">{{ note }}</p>
								<RouterLink v-if="home?.reviews.length" to="/pms/reviews" class="text-[13px] text-white/75 underline-offset-2 hover:text-white hover:underline">
									See all my reviews ({{ given }} of {{ home.reviews.length }} given)
								</RouterLink>
							</div>
						</div>
					</div>
				</div>

				<!-- The colleagues still to review circle the company's mark -->
				<div class="relative mx-auto hidden aspect-square w-full max-w-[540px] lg:block" aria-hidden="true">
					<span v-for="(size, index) in RINGS" :key="size" class="ring" :class="{ filled: index >= 2 }" :style="{ width: `${size}%`, height: `${size}%` }" />
					<span class="absolute left-1/2 top-1/2 flex size-[22%] -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-white/10">
						<img v-if="home?.company_logo" :src="home.company_logo" alt="" class="max-h-[60%] max-w-[70%] object-contain" />
						<span v-else class="lucide-users-round size-1/3 text-white/80" />
					</span>
					<span v-for="square in SQUARES" :key="square.angle" class="square" :style="place(square.angle, square.ring)" />
					<span
						v-for="(bubble, index) in bubbles"
						:key="bubble.key"
						class="bubble"
						:title="bubble.title"
						:style="{ ...place(BUBBLE_SPOTS[index].angle, BUBBLE_SPOTS[index].ring), background: BUBBLE_COLOURS[index] }"
					>
						<span v-if="bubble.label">{{ bubble.label }}</span>
						<span v-else class="lucide-sparkles size-5" />
					</span>
				</div>
			</div>
		</section>
	</div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue"
import { useRoute, useRouter } from "vue-router"
import PageHeader from "@/components/layout/PageHeader.vue"
import { getFeedbackHome, type FeedbackHome } from "@/data/pmsReview"
import { initials } from "@/utils/format"

/**
 * Where a reviewer starts their 360 reviews. A link may name the colleague to review, as the company
 * sites' review links do (?reviewer=…&reviewee=…&fiscal_year=…); Start Review then opens that review.
 * Reviews are only ever given by the employee signed in.
 */
const route = useRoute()
const router = useRouter()
const home = ref<FeedbackHome | null>(null)
const loading = ref(true)

// Ring sizes, as a share of the picture's width
const RINGS = [100, 88, 68, 40]
const SQUARES = [
	{ angle: 205, ring: 68 },
	{ angle: 62, ring: 100 },
]
const BUBBLE_SPOTS = [
	{ angle: -55, ring: 88 },
	{ angle: 150, ring: 88 },
	{ angle: 25, ring: 88 },
	{ angle: 250, ring: 100 },
	{ angle: 95, ring: 68 },
]
const BUBBLE_COLOURS = ["#fdf1c4", "#fbc8e1", "#dccbfb", "#c8f0d6", "#c9defb"]

onMounted(async () => {
	try {
		home.value = await getFeedbackHome()
	} finally {
		loading.value = false
	}
})

const query = (key: string) => (typeof route.query[key] === "string" ? (route.query[key] as string) : "")
const pending = computed(() => home.value?.reviews.filter((r) => r.status === "Pending") || [])
const given = computed(() => (home.value?.reviews || []).filter((r) => r.status === "Completed").length)

// The review the link names, when it is still to do; otherwise the next one
const linked = computed(() => {
	const reviewee = query("reviewee")
	const year = query("fiscal_year")
	return reviewee ? pending.value.find((r) => r.reviewee === reviewee && (!year || r.fiscal_year === year)) : undefined
})
const next = computed(() => linked.value || pending.value[0])

/** Why the page cannot start the review the visitor may expect. */
const notes = computed(() => {
	if (loading.value || !home.value) return []
	if (!home.value.employee) {
		return ["Your login is not linked to an employee record, so no review can be asked of you. Ask HR to set your user on your employee record."]
	}
	const notes: string[] = []
	const reviewer = query("reviewer")
	if (reviewer && reviewer !== home.value.employee) {
		notes.push(`This link was sent to ${reviewer}. You are signed in as ${home.value.employee_name}, and a review is given by the person it is asked of.`)
	}
	const reviewee = query("reviewee")
	if (reviewee && !linked.value) {
		const done = home.value.reviews.find((r) => r.reviewee === reviewee && r.status === "Completed")
		notes.push(done ? `You have reviewed ${done.reviewee_name} already.` : `No review of ${reviewee} is asked of you.`)
	}
	if (!pending.value.length) notes.push(home.value.reviews.length ? "You have given every review asked of you. Thank you." : "No review is asked of you yet.")
	return notes
})

// Up to five colleagues still to review; a sparkle stands in when there are fewer than three
const bubbles = computed(() => {
	const people = pending.value.slice(0, 5).map((r) => ({ key: r.name, label: initials(r.reviewee_name), title: r.reviewee_name }))
	while (people.length < 3) people.push({ key: `spark-${people.length}`, label: "", title: "" })
	return people
})

/** Absolute position of a point on a ring, at an angle in degrees from the right, clockwise. */
function place(angle: number, ring: number) {
	const radius = ring / 2
	const radians = (angle * Math.PI) / 180
	return { left: `${50 + radius * Math.cos(radians)}%`, top: `${50 + radius * Math.sin(radians)}%` }
}

function start() {
	if (next.value) router.push(`/pms/reviews/${encodeURIComponent(next.value.name)}`)
}
</script>

<style scoped>
/* The hero keeps its own colours in light and dark mode, as a branded welcome does */
.hero {
	background: radial-gradient(circle at 62% 42%, #2156b0 0%, #1a3f86 38%, #14295c 100%);
}
.ring {
	position: absolute;
	left: 50%;
	top: 50%;
	transform: translate(-50%, -50%);
	border-radius: 9999px;
	border: 1px solid rgb(255 255 255 / 0.14);
}
.ring.filled {
	background: rgb(255 255 255 / 0.04);
}
.square {
	position: absolute;
	width: 30px;
	height: 30px;
	border-radius: 5px;
	background: #2a2f3a;
	transform: translate(-50%, -50%) rotate(28deg);
}
.bubble {
	position: absolute;
	display: flex;
	width: 72px;
	height: 72px;
	align-items: center;
	justify-content: center;
	border-radius: 9999px;
	color: #1d2433;
	font-size: 17px;
	font-weight: 700;
	box-shadow: 0 10px 24px rgb(0 0 0 / 0.25);
	transform: translate(-50%, -50%);
}
</style>
