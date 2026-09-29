<template>
	<div class="">
		<CollapsibleSection :label="__('Visibility')">
			<div class="flex flex-col gap-y-4">
				<BooleanSwitch
					size="sm"
					v-model="doc.upcoming"
					:label="__('Upcoming')"
					:description="__('Not yet open for enrollment.')"
					@update:modelValue="markDirty()"
				/>
				<BooleanSwitch
					size="sm"
					v-model="doc.featured"
					:label="__('Featured')"
					:description="__('Highlight on the homepage.')"
					@update:modelValue="markDirty()"
				/>
				<BooleanSwitch
					size="sm"
					v-model="selfEnrollment"
					:label="__('Self enrollment')"
					:description="__('Let users enroll themselves.')"
				/>
			</div>
		</CollapsibleSection>

		<CollapsibleSection :label="__('Pricing and certification')">
			<div class="flex flex-col gap-y-4">
				<FormControl
					:modelValue="courseType"
					type="select"
					:label="__('Course type')"
					:options="courseTypeOptions"
					variant="outline"
					@update:modelValue="setCourseType"
				/>
				<p class="text-p-sm text-ink-gray-6">
					{{ courseTypeHint }}
				</p>

				<template v-if="isChargingType">
					<Link
						v-model="doc.currency"
						doctype="Currency"
						:label="__('Currency')"
						:filters="{ enabled: 1 }"
						:placeholder="__('Select currency')"
						variant="outline"
						:required="true"
						@update:modelValue="markDirty()"
					/>
					<FormControl
						v-model="doc.course_price"
						type="number"
						min="0"
						:label="isFeaturedType ? __('Upgrade price') : __('Course price')"
						variant="outline"
						:required="true"
						@input="markDirty()"
					/>
				</template>

				<div class="border-t -mx-5" />

				<BooleanSwitch
					size="sm"
					v-model="doc.enable_certification"
					:label="__('Completion certificate')"
					:description="
						__('Issue a free certificate when learners complete the course.')
					"
					@update:modelValue="markDirty()"
				/>

				<!-- The paid-certificate upsell is a free-course offer: a Paid or
				     Featured course already collects money for course access. -->
				<template v-if="!isChargingType">
					<BooleanSwitch
						size="sm"
						:modelValue="doc.paid_certificate"
						:label="__('Paid certificate')"
						:description="
							__(
								'Sell an evaluator-graded certificate alongside this free course.'
							)
						"
						@update:modelValue="setPaidCertificate"
					/>
					<template v-if="doc.paid_certificate">
						<Link
							v-model="doc.currency"
							doctype="Currency"
							:label="__('Currency')"
							:filters="{ enabled: 1 }"
							:placeholder="__('Select currency')"
							variant="outline"
							:required="true"
							@update:modelValue="markDirty()"
						/>
						<FormControl
							v-model="doc.course_price"
							type="number"
							min="0"
							:label="__('Certificate price')"
							variant="outline"
							:required="true"
							@input="markDirty()"
						/>
						<Link
							ref="evaluatorLinkRef"
							v-model="doc.evaluator"
							doctype="Course Evaluator"
							:label="__('Evaluator')"
							:placeholder="__('Select evaluator')"
							variant="outline"
							:onCreate="openEvaluatorModal"
							@update:modelValue="markDirty()"
						/>
						<FormControl
							v-model="doc.timezone"
							type="combobox"
							:label="__('Timezone')"
							:options="timezoneOptions"
							:placeholder="__('Select timezone')"
							variant="outline"
							@update:modelValue="markDirty()"
						/>
					</template>
				</template>

				<div
					v-if="doc?.enable_certification || doc?.paid_certificate"
					class="flex flex-wrap items-center gap-1 text-p-sm text-ink-gray-6"
				>
					<span>
						{{
							__(
								'Certificates render from a Print Format. Build or customize templates from the desk.'
							)
						}}
					</span>
					<button
						type="button"
						class="font-medium text-ink-gray-8 underline"
						@click="openPrintFormats"
					>
						{{ __('Manage templates') }}
					</button>
				</div>
			</div>
		</CollapsibleSection>

		<CollapsibleSection :label="__('Licensing')">
			<div class="flex flex-col gap-y-4">
				<FormControl
					v-model="doc.license"
					type="select"
					:label="__('License')"
					:options="licenseOptions"
					variant="outline"
					@update:modelValue="markDirty()"
				/>
				<template v-if="doc.license === 'Custom' || doc.license_url">
					<FormControl
						v-model="doc.license_url"
						type="text"
						:label="__('License URL')"
						:description="
							__(
								'Link to the license text. Required when the license is Custom.'
							)
						"
						:placeholder="__('https://example.com/license')"
						variant="outline"
						@change="markDirty()"
					/>
				</template>
			</div>
		</CollapsibleSection>
	</div>

	<NewMemberModal
		v-model="showMemberModal"
		:defaultRoles="['batch_evaluator']"
		@created="onEvaluatorCreated"
	/>

	<Dialog
		v-model:open="showPaymentsAppModal"
		:title="__('Payments app required')"
		:actions="[
			{
				label: __('Get the Payments app'),
				variant: 'solid',
				onClick: ({ close }: any) => {
					openPaymentsApp()
					close()
				},
			},
		]"
	>
		<template #default>
			<p class="text-p-base text-ink-gray-7">
				{{
					__(
						'Selling a paid course or certificate needs the Payments app. Install it from the Frappe Marketplace, then turn on pricing here.'
					)
				}}
			</p>
		</template>
	</Dialog>
</template>

<script setup lang="ts">
import { Dialog, FormControl, createResource } from 'frappe-ui'
import BooleanSwitch from '@/components/Controls/BooleanSwitch.vue'
import { computed, inject, ref } from 'vue'
import CollapsibleSection from '@/components/CollapsibleSection.vue'
import Link from '@/components/Controls/Link.vue'
import NewMemberModal from '@/components/Modals/NewMemberModal.vue'
import { useSettings } from '@/stores/settings'
import type { CourseFormContext, Resource } from '@/types'

const { resource, markDirty } = inject<CourseFormContext>('courseForm')!
const dayjs = inject('$dayjs') as typeof import('dayjs')

const licenseOptions = [
	{ label: 'All Rights Reserved', value: 'All Rights Reserved' },
	{ label: 'CC BY', value: 'CC BY' },
	{ label: 'CC BY-SA', value: 'CC BY-SA' },
	{ label: 'CC BY-NC', value: 'CC BY-NC' },
	{ label: 'CC BY-NC-SA', value: 'CC BY-NC-SA' },
	{ label: 'CC BY-ND', value: 'CC BY-ND' },
	{ label: 'CC BY-NC-ND', value: 'CC BY-NC-ND' },
	{ label: 'Public Domain', value: 'Public Domain' },
	{ label: 'Custom', value: 'Custom' },
]

const settingsStore = useSettings()
// Only block when we positively know the app is missing; if settings haven't
// loaded yet, let it through (the backend validation is the hard guard).
const paymentsAppMissing = computed<boolean>(
	() =>
		!!settingsStore.settings.data &&
		!settingsStore.settings.data.is_payments_app_installed
)

const doc = computed(() => resource.doc)
const evaluatorLinkRef = ref<{ reload: () => void } | null>(null)
const showMemberModal = ref<boolean>(false)
const showPaymentsAppModal = ref<boolean>(false)

const publishedOnLabel = computed<string>(() =>
	doc.value?.published_on
		? dayjs(doc.value.published_on).format('DD MMM YYYY')
		: ''
)

const selfEnrollment = computed<boolean>({
	get: () => !resource.doc?.disable_self_learning,
	set: (val: boolean) => {
		if (!resource.doc) return
		resource.doc.disable_self_learning = val ? 0 : 1
		markDirty()
	},
})

const COURSE_TYPES = ['Free', 'Paid', 'Featured'] as const
type CourseType = (typeof COURSE_TYPES)[number]

const COURSE_TYPE_LABELS: Record<CourseType, string> = {
	Free: 'Free',
	Paid: 'Paid',
	Featured: 'Featured',
}

const courseTypeOptions = COURSE_TYPES.map((value) => ({
	label: __(COURSE_TYPE_LABELS[value]),
	value,
}))

// `course_type` is the source of truth: `LMS Course.sync_course_type` re-derives
// the legacy `paid_course` flag from it as the first step of every save, so a
// change written only to `paid_course` is silently discarded. Fall back to Free
// for a course saved before the type existed.
const courseType = computed<CourseType>(() => {
	const value = doc.value?.course_type
	return COURSE_TYPES.includes(value as CourseType) ? (value as CourseType) : 'Free'
})

// Paid charges at enrollment, Featured charges at the upgrade step. Both need
// an amount, both are off the free-course path.
const isChargingType = computed<boolean>(() => courseType.value !== 'Free')
const isFeaturedType = computed<boolean>(() => courseType.value === 'Featured')

const courseTypeHint = computed<string>(() => {
	switch (courseType.value) {
		case 'Paid':
			return __(
				'Learners pay to enroll. Payment is required to reach the quizzes, assignments and certificate.'
			)
		case 'Featured':
			return __(
				'Lessons and chapters stay free. Learners pay a one-time upgrade to reach the quizzes, assignments and certificate.'
			)
		default:
			return __('Anyone can enroll and work through the whole course at no cost.')
	}
})

function setCourseType(value: CourseType | string) {
	if (!resource.doc) return
	const next = COURSE_TYPES.includes(value as CourseType)
		? (value as CourseType)
		: 'Free'
	if (next !== 'Free' && paymentsAppMissing.value) {
		// Leave `course_type` untouched, so the select keeps showing the
		// current value and the course is not left half-switched.
		showPaymentsAppModal.value = true
		return
	}
	resource.doc.course_type = next
	// Keep the legacy flag matching so the form reads correctly without a
	// reload; the backend re-derives it anyway.
	resource.doc.paid_course = next === 'Paid' ? 1 : 0
	// A paid certificate is a free-course upsell. A course that already charges
	// for access should not also sell one, so clear it on the way out of Free.
	if (next !== 'Free') resource.doc.paid_certificate = 0
	// The amount is intentionally left alone: it is inert while the course is
	// free, it is what the user wants if they switch back, and wiping it would
	// destroy data on a misclick.
	markDirty()
}

function setPaidCertificate(val: boolean) {
	if (!resource.doc) return
	if (val && paymentsAppMissing.value) {
		showPaymentsAppModal.value = true
		return
	}
	resource.doc.paid_certificate = val ? 1 : 0
	markDirty()
}

function openPaymentsApp() {
	window.open('https://frappecloud.com/marketplace/apps/payments', '_blank')
}

const timezoneResource = createResource({
	url: 'frappe.geo.country_info.get_country_timezone_info',
	auto: true,
	transform: (data: { all_timezones: string[] }) => data.all_timezones,
}) as Resource<string[] | null>

const timezoneOptions = computed<{ label: string; value: string }[]>(() =>
	(timezoneResource.data || []).map((tz) => ({ label: tz, value: tz }))
)

function openEvaluatorModal() {
	showMemberModal.value = true
}

function openPrintFormats() {
	window.open('/app/print-format?doc_type=LMS Certificate', '_blank')
}

function onEvaluatorCreated(created: { name: string }) {
	if (!resource.doc) return
	resource.doc.evaluator = created.name
	evaluatorLinkRef.value?.reload()
	markDirty()
}
</script>
