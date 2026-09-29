<template>
	<div class="w-full px-5 pt-4 pb-14 sm:px-8 lg:px-10">
		<div class="mx-auto w-full max-w-6xl">
			<header class="flex flex-wrap items-end justify-between gap-3">
				<div>
					<h1 class="text-3xl font-bold leading-tight text-ink-gray-9">
						{{ __('Certificate Management') }}
					</h1>
					<p class="mt-2 max-w-2xl text-[15px] leading-6 text-ink-gray-6">
						{{
							__(
								'Review, revoke and regenerate automatic certificates. Revoking keeps the issuance history; regenerating keeps the same certificate ID.'
							)
						}}
					</p>
				</div>
				<Button variant="outline" :loading="certificates.loading" @click="reload">
					{{ __('Refresh') }}
				</Button>
			</header>

			<div class="mt-6 grid gap-3 sm:grid-cols-3">
				<FormControl
					v-model="filters.status"
					type="select"
					:label="__('Status')"
					:options="statusOptions"
				/>
				<FormControl
					v-model="filters.certificate_type"
					type="select"
					:label="__('Type')"
					:options="typeOptions"
				/>
				<Link v-model="filters.course" doctype="LMS Course" :label="__('Course')" />
			</div>

			<LoadingIndicator v-if="certificates.loading && !certificates.data" class="mt-10" />

			<div v-else-if="certificates.error" class="mt-10 rounded-lg border border-outline-red-1 bg-surface-red-1 px-4 py-3 text-sm text-ink-gray-8">
				{{ certificates.error.messages?.[0] || __('Could not load certificates.') }}
			</div>

			<div v-else class="mt-8 overflow-x-auto rounded-xl border border-outline-gray-2 bg-surface-base">
				<table class="w-full min-w-[820px] text-left text-sm">
					<thead class="border-b border-outline-gray-2 text-xs uppercase tracking-wide text-ink-gray-5">
						<tr>
							<th class="px-4 py-3 font-medium">{{ __('Certificate ID') }}</th>
							<th class="px-4 py-3 font-medium">{{ __('Holder') }}</th>
							<th class="px-4 py-3 font-medium">{{ __('Type') }}</th>
							<th class="px-4 py-3 font-medium">{{ __('Awarded for') }}</th>
							<th class="px-4 py-3 font-medium">{{ __('Issued') }}</th>
							<th class="px-4 py-3 font-medium">{{ __('Status') }}</th>
							<th class="px-4 py-3 font-medium"></th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="certificate in certificates.data"
							:key="certificate.certificate_id"
							class="border-b border-outline-gray-1 last:border-0"
						>
							<td class="px-4 py-3 font-mono text-xs text-ink-gray-7">
								{{ certificate.certificate_id }}
							</td>
							<td class="px-4 py-3 text-ink-gray-8">{{ certificate.member_name }}</td>
							<td class="px-4 py-3 text-ink-gray-7">
								{{ certificate.certificate_type }}
							</td>
							<td class="px-4 py-3 text-ink-gray-8">
								{{
									certificate.lesson_title ||
									certificate.chapter_title ||
									certificate.course_title ||
									certificate.batch_title ||
									'—'
								}}
							</td>
							<td class="px-4 py-3 text-ink-gray-7">
								{{ formatDate(certificate.issue_date) }}
							</td>
							<td class="px-4 py-3">
								<span
									class="rounded-full px-2.5 py-1 text-xs font-medium"
									:class="
										certificate.status === 'Revoked'
											? 'bg-surface-red-1 text-ink-red-1'
											: 'bg-surface-green-1 text-ink-green-1'
									"
								>
									{{ certificate.status || __('Valid') }}
								</span>
							</td>
							<td class="px-4 py-3">
								<div class="flex items-center justify-end gap-1">
									<Button
										size="sm"
										variant="ghost"
										:disabled="busy === certificate.certificate_id"
										@click="regenerate(certificate)"
									>
										{{ __('Regenerate') }}
									</Button>
									<Button
										v-if="certificate.status !== 'Revoked'"
										size="sm"
										variant="ghost"
										theme="red"
										:disabled="busy === certificate.certificate_id"
										@click="revoke(certificate)"
									>
										{{ __('Revoke') }}
									</Button>
									<Button
										v-else
										size="sm"
										variant="ghost"
										:disabled="busy === certificate.certificate_id"
										@click="reinstate(certificate)"
									>
										{{ __('Reinstate') }}
									</Button>
								</div>
							</td>
						</tr>
						<tr v-if="!certificates.data?.length">
							<td colspan="7" class="px-4 py-10 text-center text-ink-gray-5">
								{{ __('No certificates found.') }}
							</td>
						</tr>
					</tbody>
				</table>
			</div>

			<div class="mt-6 rounded-xl border border-outline-gray-2 bg-surface-base p-5">
				<h2 class="text-[15px] font-semibold text-ink-gray-9">
					{{ __('Issue missing certificates') }}
				</h2>
				<p class="mt-1 text-sm text-ink-gray-6">
					{{
						__(
							'Runs a full sweep for a course and issues anything a learner has earned but not yet received. Safe to run more than once.'
						)
					}}
				</p>
				<div class="mt-4 flex flex-wrap items-end gap-3">
					<div class="w-full sm:w-80">
						<Link v-model="backfillCourse" doctype="LMS Course" :label="__('Course')" />
					</div>
					<Button
						variant="solid"
						:loading="backfilling"
						:disabled="!backfillCourse"
						@click="backfill"
					>
						{{ __('Run backfill') }}
					</Button>
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import {
	Button,
	FormControl,
	LoadingIndicator,
	call,
	createResource,
	toast,
	usePageMeta,
} from 'frappe-ui'
import { inject, ref, watch } from 'vue'
import { sessionStore } from '@/stores/session'
import Link from '@/components/Controls/Link.vue'

const { brand } = sessionStore()
const dayjs = inject('$dayjs')

usePageMeta(() => ({
	title: __('Certificate Management'),
	icon: brand.favicon,
}))

const statusOptions = [
	{ label: __('All'), value: '' },
	{ label: __('Valid'), value: 'Valid' },
	{ label: __('Revoked'), value: 'Revoked' },
]
const typeOptions = [
	{ label: __('All'), value: '' },
	{ label: __('Course'), value: 'Course' },
	{ label: __('Chapter'), value: 'Chapter' },
	{ label: __('Lesson'), value: 'Lesson' },
	{ label: __('Unit'), value: 'Unit' },
]

const filters = ref({ status: '', certificate_type: '', course: '' })

const certificates = createResource({
	url: 'lms.lms.api.get_all_certificates',
	auto: true,
})

const busy = ref(null)
const backfilling = ref(false)
const backfillCourse = ref('')

const formatDate = (date) => (date ? dayjs(date).format('DD MMM YYYY') : '')

function reload() {
	// createResource takes the params object itself as the first argument.
	// Errors are already exposed through certificates.error, so swallow the
	// rejection here to keep the deep watcher from raising an unhandled promise.
	return certificates.reload(cleanFilters()).catch(() => {})
}

function cleanFilters() {
	// Only send filters that are actually set: the endpoint matches each one
	// against a real column, so an empty value must be omitted, not sent.
	const params = {}
	for (const [key, value] of Object.entries(filters.value)) {
		if (value) params[key] = value
	}
	return params
}

watch(filters, reload, { deep: true })

async function run(method, certificate) {
	busy.value = certificate.certificate_id
	try {
		await call(`lms.lms.api.${method}`, { certificate_id: certificate.certificate_id })
		await reload()
	} catch (error) {
		toast.error(error.messages?.[0] || __('The action could not be completed.'))
	} finally {
		busy.value = null
	}
}

const regenerate = (certificate) => run('regenerate_certificate_pdf', certificate)
const revoke = (certificate) => run('revoke_certificate', certificate)
const reinstate = (certificate) => run('reinstate_certificate', certificate)

async function backfill() {
	if (!backfillCourse.value) return
	backfilling.value = true
	try {
		const { issued } = await call('lms.lms.api.backfill_course_certificates', {
			course: backfillCourse.value,
		})
		toast.success(__('{0} certificate(s) issued').replace('{0}', String(issued)))
		await reload()
	} catch (error) {
		toast.error(error.messages?.[0] || __('The backfill could not be completed.'))
	} finally {
		backfilling.value = false
	}
}
</script>
