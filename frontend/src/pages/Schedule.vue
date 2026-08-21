<template>
	<div class="px-5 pt-4">
		<BackButton />
	</div>
	<div class="flex flex-col px-5 pb-20 pt-2">
		<div class="mx-auto flex w-full max-w-6xl flex-1 flex-col">
			<header class="mb-4 flex flex-wrap items-center justify-between gap-3">
				<div>
					<h1 class="text-lg-semibold text-ink-gray-9">
						{{ __('Schedule') }}
					</h1>
					<p class="text-sm text-ink-gray-6">
						{{ __('Plan quizzes and assignments on a calendar.') }}
					</p>
				</div>
				<div
					class="flex items-center gap-4 text-xs font-medium text-ink-gray-6"
				>
					<span class="flex items-center gap-1.5">
						<span
							class="size-2.5 rounded-full"
							style="background: var(--ink-violet-7)"
						></span>
						{{ __('Quiz') }}
					</span>
					<span class="flex items-center gap-1.5">
						<span
							class="size-2.5 rounded-full"
							style="background: var(--ink-orange-7)"
						></span>
						{{ __('Assignment') }}
					</span>
					<span class="flex items-center gap-1.5">
						<span
							class="size-2.5 rounded-full"
							style="background: var(--ink-cyan-7)"
						></span>
						{{ __('Batch') }}
					</span>
					<span class="flex items-center gap-1.5">
						<span
							class="size-2.5 rounded-full"
							style="background: var(--ink-blue-7)"
						></span>
						{{ __('Lesson / Chapter') }}
					</span>
					<span class="flex items-center gap-1.5">
						<span
							class="size-2.5 rounded-full"
							style="background: var(--ink-amber-7)"
						></span>
						{{ __('Upcoming course') }}
					</span>
				</div>
			</header>
			<div
				v-if="loading"
				class="flex flex-1 items-center justify-center py-24"
			>
				<LoadingIndicator class="size-5 text-ink-gray-5" />
			</div>
			<div
				v-else
				class="min-h-0 flex-1 overflow-hidden rounded-lg border border-outline-gray-2 bg-surface-base shadow-sm"
			>
				<Calendar
					:config="calendarConfig"
					:events="allCalendarEvents"
					:onCellClick="isAdmin ? openScheduleModal : null"
					@update="updateScheduled"
					@delete="deleteScheduled"
				>
					<template #header="{ currentMonthYear, decrement, increment }">
						<div class="flex items-center justify-between p-3">
							<span class="text-lg-semibold text-ink-gray-9">
								{{ currentMonthYear }}
							</span>
							<div class="flex gap-x-1">
								<Button
									@click="decrement()"
									variant="ghost"
									class="h-4 w-4"
									icon="lucide-chevron-left"
									:label="__('Previous')"
								/>
								<Button
									@click="increment()"
									variant="ghost"
									class="h-4 w-4"
									icon="lucide-chevron-right"
									:label="__('Next')"
								/>
							</div>
						</div>
					</template>
					<template #event-popover-content="{ calendarEvent, close }">
						<div class="w-64 space-y-2 p-2.5 text-sm">
							<div>
								<div class="mb-0.5 font-medium text-ink-gray-9">
									{{ calendarEvent.title }}
								</div>
								<div
									v-if="calendarEvent.course"
									class="mb-1 text-xs text-ink-gray-6"
								>
									{{ calendarEvent.course }}
								</div>
								<div class="flex items-center gap-2 text-xs text-ink-gray-7">
									<span
										class="lucide-calendar-days size-3.5 text-ink-gray-5"
									/>
									{{ popoverDateLabel(calendarEvent) }}
								</div>
							</div>
<div
							class="flex items-center justify-between gap-2 border-t border-outline-gray-1 pt-2"
						>
							<Button
								v-if="
									isAdmin &&
									['quiz', 'assignment'].includes(calendarEvent.kind)
								"
								variant="outline"
									theme="red"
									size="sm"
									:label="__('Remove Schedule')"
									@click="clearSchedule(calendarEvent, close)"
								/>
								<router-link
									:to="eventRoute(calendarEvent)"
									@click="close"
								>
									<Button
										variant="solid"
										size="sm"
										:label="__('Open')"
									/>
								</router-link>
							</div>
						</div>
					</template>
				</Calendar>
			</div>
			<p
				v-if="!loading && !allCalendarEvents.length"
				class="mt-3 text-center text-sm text-ink-gray-6"
			>
				{{
					isAdmin
						? __(
								'Nothing scheduled yet. Click any day on the calendar to schedule a quiz or assignment.'
							)
						: __('No quizzes or assignments scheduled for you yet.')
				}}
			</p>
		</div>
	</div>

	<Dialog v-model:open="showCreateModal" size="lg">
		<template #body>
			<div class="p-5 text-base">
				<div class="text-lg-semibold text-ink-gray-9 mb-5">
					{{ __('Schedule on the Calendar') }}
				</div>
				<div class="space-y-4">
					<FormControl
						v-model="newItem.kind"
						type="select"
						:options="kindOptions"
						:label="__('Type')"
						:required="true"
					/>
					<FormControl
						v-model="newItem.title"
						:label="__('Title')"
						:required="true"
					/>
					<Link
						v-model="newItem.course"
						:label="__('Course')"
						doctype="LMS Course"
						placeholder=" "
					/>
					<div class="grid grid-cols-2 gap-x-3">
						<FormControl
							v-model="newItem.scheduled_date"
							type="date"
							:label="__('Scheduled Date')"
							:required="true"
						/>
						<FormControl
							v-model="newItem.scheduled_time"
							type="time"
							:label="__('Scheduled Time')"
							format="h:mm A"
						/>
					</div>
					<div v-if="newItem.kind === 'assignment'">
						<div class="text-p-sm-medium text-ink-gray-7 mb-1.5">
							{{ __('Question') }}
							<span class="text-ink-red-6">*</span>
						</div>
						<textarea
							v-model="newItem.question"
							:placeholder="__('Describe the assignment')"
							class="block w-full rounded-md border border-outline-gray-2 bg-surface-gray-2 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-[#16A34A]/40"
							rows="3"
						></textarea>
					</div>
				</div>
			</div>
		</template>
		<template #actions>
			<Button variant="solid" :label="__('Create & Schedule')" @click="createScheduled">
				<template #prefix>
					<span class="lucide-plus size-4" />
				</template>
			</Button>
		</template>
	</Dialog>
</template>
<script setup>
import {
	Button,
	Calendar,
	call,
	createListResource,
	createResource,
	Dialog,
	FormControl,
	LoadingIndicator,
	toast,
	usePageMeta,
} from 'frappe-ui'
import { computed, inject, reactive, ref, watch } from 'vue'
import BackButton from '@/components/BackButton.vue'
import Link from '@/components/Controls/Link.vue'
import { sessionStore } from '@/stores/session'

const { brand } = sessionStore()
const user = inject('$user')
const dayjs = inject('$dayjs')
const showCreateModal = ref(false)

const isAdmin = computed(() => {
	return (
		user.data?.is_moderator ||
		user.data?.is_instructor ||
		user.data?.is_evaluator ||
		user.data?.is_system_manager
	)
})

const calendarConfig = {
	defaultMode: 'Month',
	disableModes: ['Day', 'Week'],
	enableShortcuts: false,
}

const mapEvent = (d, kind) => {
	let mapped = Object.assign({}, d)
	mapped.kind = kind
	mapped.id = d.name
	mapped.docName = d.name
	mapped.fromDate = d.scheduled_date
	mapped.toDate = d.scheduled_date
	mapped.fromTime = d.scheduled_time
	mapped.toTime = d.scheduled_time
	mapped.color = kind == 'quiz' ? 'violet' : 'orange'
	return mapped
}

const mapBatchEvent = (d) => ({
	...d,
	kind: 'batch',
	id: `batch:${d.name}`,
	docName: d.name,
	title: d.title,
	fromDate: d.start_date,
	toDate: d.end_date || d.start_date,
	fromTime: d.start_time || '',
	toTime: d.end_time || '',
	color: 'cyan',
})

const mapTimetableEvent = (d, batchTitles) => ({
	...d,
	kind: 'session',
	id: `tt:${d.name}`,
	docName: d.name,
	title: d.title,
	fromDate: d.date,
	toDate: d.date,
	fromTime: d.start_time || '',
	toTime: d.end_time || '',
	color: 'blue',
	course: batchTitles[d.batch] || d.batch,
})

const mapCourseEvent = (d) => ({
	...d,
	kind: 'course',
	id: `course:${d.name}`,
	docName: d.name,
	title: d.title,
	fromDate: d.published_on,
	toDate: d.published_on,
	fromTime: '',
	toTime: '',
	color: 'amber',
})

const quizzes = createListResource({
	doctype: 'LMS Quiz',
	filters: {
		scheduled_date: ['is', 'set'],
	},
	fields: ['name', 'title', 'scheduled_date', 'scheduled_time', 'course'],
	auto: true,
	cache: ['schedule_quizzes'],
	pageLength: 500,
	transform(data) {
		return data.map((d) => mapEvent(d, 'quiz'))
	},
})

const assignments = createListResource({
	doctype: 'LMS Assignment',
	filters: {
		scheduled_date: ['is', 'set'],
	},
	fields: ['name', 'title', 'scheduled_date', 'scheduled_time', 'course'],
	auto: true,
	cache: ['schedule_assignments'],
	pageLength: 500,
	transform(data) {
		return data.map((d) => mapEvent(d, 'assignment'))
	},
})

const scheduleExtra = createResource({
	url: 'lms.lms.api.get_schedule_calendar_events',
	auto: true,
	cache: ['schedule_extra'],
})

const loading = computed(
	() =>
		((quizzes.loading && !quizzes.data) || (assignments.loading && !assignments.data) || scheduleExtra.loading) &&
		!quizzes.data &&
		!assignments.data &&
		!scheduleExtra.data
)

const enrolledCourses = createResource({
	url: 'frappe.client.get_list',
	makeParams: () => ({
		doctype: 'LMS Enrollment',
		fields: ['course'],
		filters: {
			member: user.data?.name,
		},
		limit_page_length: 0,
	}),
	auto: false,
})

watch(
	() => user.data,
	(data) => {
		if (data && !isAdmin.value) {
			enrolledCourses.submit()
		}
	},
	{ immediate: true }
)

const calendarEvents = computed(() => {
	const events = [...(quizzes.data || []), ...(assignments.data || [])]
	if (isAdmin.value) return events
	const enrolled = new Set(
		(enrolledCourses.data || []).map((e) => e.course)
	)
	return events.filter((e) => enrolled.has(e.course))
})

const batchCalendarEvents = computed(() => {
	const data = scheduleExtra.data?.batches || []
	return data.map(mapBatchEvent)
})

const timetableCalendarEvents = computed(() => {
	const batchTitles = Object.fromEntries(
		(scheduleExtra.data?.batches || []).map((b) => [b.name, b.title])
	)
	return (scheduleExtra.data?.timetable || []).map((d) =>
		mapTimetableEvent(d, batchTitles)
	)
})

const courseCalendarEvents = computed(() => {
	return (scheduleExtra.data?.upcoming_courses || []).map(mapCourseEvent)
})

const allCalendarEvents = computed(() => {
	return [
		...calendarEvents.value,
		...batchCalendarEvents.value,
		...timetableCalendarEvents.value,
		...courseCalendarEvents.value,
	]
})

const popoverDateLabel = (event) => {
	const date = dayjs(event.scheduled_date || event.fromDate).format(
		'ddd, MMM D, YYYY'
	)
	const time = event.scheduled_time || event.fromTime
	return time
		? `${date} · ${dayjs(time, 'HH:mm:ss').format('h:mm A')}`
		: date
}

const eventRoute = (event) => {
	if (event.kind == 'quiz') {
		return isAdmin.value
			? {
					name: 'QuizForm',
					params: { quizID: event.id },
				}
			: {
					name: 'QuizPage',
					params: { quizID: event.id },
				}
	}
	if (event.kind == 'assignment') {
		if (isAdmin.value) {
			return {
				name: 'Assignments',
				query: { assignmentID: event.id },
			}
		}
		return event.course
			? { name: 'CourseDetail', params: { courseName: event.course } }
			: { name: 'Courses' }
	}
	if (event.kind == 'batch' || event.kind == 'session') {
		const batchName =
			event.kind == 'batch' ? event.docName : event.course
		return { name: 'BatchDetail', params: { batchName } }
	}
	if (event.kind == 'course') {
		return { name: 'CourseDetail', params: { courseName: event.docName } }
	}
	return event.course
		? { name: 'CourseDetail', params: { courseName: event.course } }
		: { name: 'Courses' }
}

const reloadSchedules = () => {
	quizzes.reload()
	assignments.reload()
	scheduleExtra.reload()
}

const clearSchedule = (event, close) => {
	if (!isAdmin.value) return
	const doctype = event.kind == 'quiz' ? 'LMS Quiz' : 'LMS Assignment'
	call('frappe.client.set_value', {
		doctype,
		name: event.id,
		fieldname: {
			scheduled_date: null,
			scheduled_time: null,
		},
	}).then(() => {
		toast.success(__('Schedule removed'))
		close?.()
		reloadSchedules()
	})
}

const updateScheduled = (event) => {
	if (!isAdmin.value || !event?.id) return
	// The built-in edit modal rebuilds the event object and drops extra fields
	// (kind/course), so the doctype is resolved from our own lists by doc name.
	const match = [...(quizzes.data || []), ...(assignments.data || [])].find(
		(e) => e.id === event.id
	)
	const doctype =
		match?.kind == 'quiz'
			? 'LMS Quiz'
			: match?.kind == 'assignment'
				? 'LMS Assignment'
				: null
	if (!doctype) return
	call('frappe.client.set_value', {
		doctype,
		name: event.id,
		fieldname: {
			scheduled_date: event.fromDate || match.scheduled_date || null,
			scheduled_time: event.fromTime || match.scheduled_time || null,
		},
	}).then(() => {
		toast.success(__('Schedule updated'))
		reloadSchedules()
	})
}

const deleteScheduled = (eventID) => {
	const event = [...(quizzes.data || []), ...(assignments.data || [])].find(
		(e) => e.id === eventID
	)
	if (event) clearSchedule(event)
}

const kindOptions = computed(() => {
	return [
		{ label: __('Quiz'), value: 'quiz' },
		{ label: __('Assignment'), value: 'assignment' },
	]
})

const newItem = reactive({
	kind: 'quiz',
	title: '',
	course: '',
	scheduled_date: '',
	scheduled_time: '',
	question: '',
})

const openScheduleModal = ({ date }) => {
	if (!isAdmin.value) return
	const iso =
		typeof date === 'string' ? date : dayjs(date).format('YYYY-MM-DD')
	newItem.kind = 'quiz'
	newItem.title = ''
	newItem.course = ''
	newItem.scheduled_date = iso
	newItem.scheduled_time = ''
	newItem.question = ''
	showCreateModal.value = true
}

const createScheduled = () => {
	if (!isAdmin.value) return
	const title = newItem.title.trim()
	if (!title) {
		toast.error(__('Title is required'))
		return
	}
	if (!newItem.scheduled_date) {
		toast.error(__('Scheduled Date is required'))
		return
	}

	const scheduled = {
		scheduled_date: newItem.scheduled_date,
		scheduled_time: newItem.scheduled_time,
	}

	if (newItem.kind == 'quiz') {
		call('frappe.client.insert', {
			doc: {
				doctype: 'LMS Quiz',
				title,
				course: newItem.course,
				passing_percentage: 60,
				...scheduled,
			},
		}).then((doc) => {
			toast.success(__('Quiz scheduled successfully'))
			showCreateModal.value = false
			quizzes.reload()
		})
	} else {
		const question = newItem.question.trim()
		if (!question) {
			toast.error(__('Question is required for an assignment'))
			return
		}
		call('frappe.client.insert', {
			doc: {
				doctype: 'LMS Assignment',
				title,
				question,
				type: 'Text',
				grade_assignment: 1,
				course: newItem.course,
				...scheduled,
			},
		}).then((doc) => {
			toast.success(__('Assignment scheduled successfully'))
			showCreateModal.value = false
			assignments.reload()
		})
	}
}

watch(
	() => user.data,
	(data) => {
		if (data && !isAdmin.value) {
			enrolledCourses.submit()
		}
	},
	{ immediate: true }
)

usePageMeta(() => {
	return {
		title: __('Schedule'),
		icon: brand.favicon,
	}
})
</script>
