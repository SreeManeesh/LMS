<template>
	<div class="mt-7 mb-10">
		<h2 class="mb-3 text-lg-semibold text-ink-gray-9">
			{{ __('Certificates') }}
		</h2>
		<div
			v-if="certificates.data?.length"
			class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4"
		>
			<button
				v-for="certificate in certificates.data"
				:key="certificate.certificate_id"
				type="button"
				class="flex flex-col text-left bg-surface-base border rounded-lg p-3 cursor-pointer hover:bg-surface-gray-1"
				@click="openCertificate(certificate)"
			>
				<div class="font-medium leading-5 mb-2 text-ink-gray-9">
					{{
						certificate.lesson_title ||
						certificate.chapter_title ||
						certificate.course_title ||
						certificate.batch_title
					}}
				</div>
				<div class="text-sm-medium text-ink-gray-7 mt-auto">
					<span> {{ __('Issued on') }}: </span>
					{{ dayjs(certificate.issue_date).format('DD MMM YYYY') }}
				</div>
			</button>
		</div>
		<div v-else class="text-sm italic text-ink-gray-5">
			{{ __('You have not received any certificates yet.') }}
		</div>
	</div>
</template>
<script setup>
import { createListResource, call, toast } from 'frappe-ui'
import { inject, onMounted } from 'vue'

const dayjs = inject('$dayjs')
const props = defineProps({
	profile: {
		type: Object,
		required: true,
	},
})

onMounted(() => {
	if (props.profile.data?.name) {
		certificates.reload()
	}
})

// Only the public certificate ID is requested. The internal document `name` is
// never sent to the browser or placed in a download URL.
const certificates = createListResource({
	doctype: 'LMS Certificate',
	filters: {
		member: props.profile.data?.name,
	},
	fields: [
		'certificate_id',
		'certificate_type',
		'status',
		'course_title',
		'chapter_title',
		'lesson_title',
		'batch_title',
		'issue_date',
	],
	cache: ['certificates', props.profile.data?.name],
})

async function openCertificate(certificate) {
	try {
		const { url } = await call('lms.lms.api.get_certificate_pdf_url', {
			certificate_id: certificate.certificate_id,
		})
		window.open(url, '_blank', 'noopener')
	} catch (error) {
		toast.error(error.messages?.[0] || __('Could not open the certificate.'))
	}
}
</script>
