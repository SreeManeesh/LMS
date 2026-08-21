<template>
	<header
		class="sticky top-0 z-10 flex items-center justify-between border-b bg-surface-base px-3 py-2.5 sm:px-5"
	>
		<Breadcrumbs class="h-7" :items="breadcrumbs" />
	</header>
	<div class="p-5">
		<div v-if="upgradeRequired">
			<div class="max-w-xl rounded-xl border border-[#DDE5ED] bg-white p-8">
				<div class="eyebrow">Featured Course</div>
				<h1
					class="mt-3 text-2xl font-bold leading-tight text-[#102B5C] [font-family:'Manrope',sans-serif]"
				>
					{{ __('Upgrade required for certification') }}
				</h1>
				<p class="mt-4 text-[15px] leading-[1.7] text-[#57708F]">
					{{
						__(
							'This Featured course lets you watch every lesson and chapter for free. To take quizzes, submit assignments and earn your certificate, complete the one-time upgrade payment.'
						)
					}}
				</p>
				<router-link
					:to="{
						name: 'Billing',
						params: { type: 'course', name: props.courseName },
					}"
					class="mt-6 inline-flex items-center justify-center gap-2 rounded-[10px] bg-[#132D63] px-6 py-3 text-base font-bold text-white shadow-[0_4px_12px_rgba(19,45,99,0.18)] transition-colors duration-200 hover:bg-[#0B214D]"
				>
					<span class="lucide-lock size-4" />
					{{ __('Upgrade Now') }}
				</router-link>
			</div>
		</div>
		<div v-else-if="certificate.data && Object.keys(certificate.data).length">
			<h1 class="text-lg-semibold text-ink-gray-9 mb-1">
				{{ __('Certification') }}
			</h1>
			<div class="text-ink-gray-9 text-sm">
				{{
					__(
						'You are already certified for this course. Click on the card below to open your certificate.'
					)
				}}
			</div>
			<button
				type="button"
				class="border p-3 w-fit min-w-60 rounded-md space-y-2 hover:bg-surface-gray-1 cursor-pointer mt-5 text-start block"
				@click="openCertificate(certificate.data)"
			>
				<div class="text-ink-gray-9 font-semibold">
					{{ courseTitle }}
				</div>
				<div class="text-sm-medium text-ink-gray-7">
					{{ __('Issued On') }}:
					{{ dayjs(certificate.data.issue_date).format('DD MMM YYYY') }}
				</div>
			</button>
		</div>
		<div v-else>
			<UpcomingEvaluations v-if="courses.length" :courses="courses" />
		</div>
	</div>
</template>
<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { Breadcrumbs, call, createResource, usePageMeta } from 'frappe-ui'
import { useRouter } from 'vue-router'
import { sessionStore } from '../../stores/session'
import UpcomingEvaluations from '@/components/UpcomingEvaluations.vue'

const courseTitle = ref(null)
const evaluator = ref(null)
const upgradeRequired = ref(false)
const { brand } = sessionStore()
const courses = ref([])
const user = inject('$user')
const dayjs = inject('$dayjs')
const router = useRouter()

const props = defineProps({
	courseName: {
		type: String,
		required: true,
	},
})

onMounted(() => {
	fetchEnrollmentDetails()
	fetchCourseDetails()
	fetchUpgradeStatus()
})

const fetchUpgradeStatus = () => {
	call('lms.lms.api.get_course_details', {
		course: props.courseName,
	})
		.then((data) => {
			upgradeRequired.value = Boolean(
				data.course_type === 'Featured' && !data.has_full_access
			)
		})
		.catch(() => {
			upgradeRequired.value = false
		})
}

const certificate = createResource({
	url: 'frappe.client.get_value',
	params: {
		doctype: 'LMS Certificate',
		filters: {
			member: user.data?.name,
			course: props.courseName,
		},
		fieldname: ['name', 'template', 'issue_date'],
	},
	cache: [user.data?.name, props.courseName],
})

const fetchEnrollmentDetails = () => {
	call('frappe.client.get_value', {
		doctype: 'LMS Enrollment',
		filters: { member: user.data?.name, course: props.courseName },
		fieldname: ['purchased_certificate'],
	}).then((data) => {
		if (data.purchased_certificate) {
			certificate.reload()
		} else {
			router.push({
				name: 'CourseDetail',
				params: { courseName: props.courseName },
			})
		}
	})
}

const fetchCourseDetails = () => {
	call('frappe.client.get_value', {
		doctype: 'LMS Course',
		filters: { name: props.courseName },
		fieldname: ['title', 'evaluator'],
	}).then((data) => {
		courseTitle.value = data.title
		evaluator.value = data.evaluator
		populateCourses()
	})
}

const populateCourses = () => {
	courses.value = [
		{
			course: props.courseName,
			title: courseTitle.value,
			evaluator: evaluator.value,
		},
	]
}

const openCertificate = (certificate) => {
	window.open(
		`/api/method/frappe.utils.print_format.download_pdf?doctype=LMS+Certificate&name=${
			certificate.name
		}&format=${encodeURIComponent(certificate.template)}`,
		'_blank'
	)
}

const breadcrumbs = computed(() => [
	{
		label: __('Courses'),
		route: { name: 'Courses' },
	},
	{
		label: courseTitle.value,
		route: { name: 'CourseDetail', params: { courseName: props.courseName } },
	},
	{
		label: __('Certification'),
	},
])

usePageMeta(() => {
	return {
		title: courseTitle.value,
		icon: brand.favicon,
	}
})
</script>
