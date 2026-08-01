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
					:events="calendarEvents"
					@click="openEvent"
					:onCellClick="openScheduleModal"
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
				</Calendar>
			</div>
			<p
				v-if="!loading && !calendarEvents.length"
				class="mt-3 text-center text-sm text-ink-gray-6"
			>
				{{
					__(
						'Nothing scheduled yet. Click any day on the calendar to schedule a quiz or assignment.'
					)
				}}
			</p>
		</div>
	</div>

	<Dialog v-model:open="showEventModal" size="sm">
		<template #body>
			<div class="p-5 text-base">
				<div class="mb-4">
					<Badge v-if="currentEvent?.kind == 'quiz'" theme="violet">
						{{ __('Quiz') }}
					</Badge>
					<Badge v-else theme="orange">
						{{ __('Assignment') }}
					</Badge>
				</div>
				<div class="text-lg-semibold text-ink-gray-9 mb-1">
					{{ currentEvent?.title }}
				</div>
				<div
					v-if="currentEvent?.course"
					class="mb-4 text-sm text-ink-gray-6"
				>
					{{ currentEvent.course }}
				</div>
				<div class="flex items-center gap-2 text-sm text-ink-gray-7">
					<span class="lucide-calendar-days size-4 text-ink-gray-5" />
					{{ eventLabel }}
				</div>
			</div>
		</template>
		<template #actions>
			<Button
				variant="outline"
				theme="red"
				:label="__('Remove Schedule')"
				@click="removeSchedule"
			/>
			<div class="flex-1"></div>
			<router-link :to="eventRoute">
				<Button variant="solid" :label="__('Open')" />
			</router-link>
		</template>
	</Dialog>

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
	Badge,
	Button,
	Calendar,
	call,
	createListResource,
	Dialog,
	FormControl,
	LoadingIndicator,
	toast,
	usePageMeta,
} from 'frappe-ui'
import { computed, inject, reactive, ref, watch } from 'vue'
import BackButton from '@/components/BackButton.vue'
import Link from '@/components/Controls/Link.vue'
import { useRouter } from 'vue-router'
import { sessionStore } from '@/stores/session'

const { brand } = sessionStore()
const user = inject('$user')
const dayjs = inject('$dayjs')
const router = useRouter()
const showEventModal = ref(false)
const showCreateModal = ref(false)
const currentEvent = ref(null)

const calendarConfig = {
	defaultMode: 'Month',
	disableModes: ['Day', 'Week'],
	enableShortcuts: false,
}

const mapEvent = (d, kind) => {
	let mapped = Object.assign({}, d)
	mapped.kind = kind
	mapped.id = d.name
	mapped.fromDate = d.scheduled_date
	mapped.toDate = d.scheduled_date
	mapped.fromTime = d.scheduled_time
	mapped.toTime = d.scheduled_time
	mapped.color = kind == 'quiz' ? 'violet' : 'orange'
	return mapped
}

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

const loading = computed(
	() => quizzes.loading && !quizzes.data && assignments.loading && !assignments.data
)

const calendarEvents = computed(() => [
	...(quizzes.data || []),
	...(assignments.data || []),
])

const openEvent = ({ calendarEvent }) => {
	currentEvent.value = calendarEvent
	showEventModal.value = true
}

const eventLabel = computed(() => {
	const event = currentEvent.value
	if (!event) return ''
	const date = dayjs(event.scheduled_date).format('ddd, MMM D, YYYY')
	if (event.scheduled_time) {
		const time = dayjs(event.scheduled_time, 'HH:mm:ss').format('h:mm A')
		return `${date} · ${time}`
	}
	return date
})

const eventRoute = computed(() => {
	const event = currentEvent.value
	if (!event) return {}
	if (event.kind == 'quiz') {
		return {
			name: 'QuizForm',
			params: { quizID: event.name },
		}
	}
	return {
		name: 'Assignments',
		query: { assignmentID: event.name },
	}
})

const removeSchedule = () => {
	const event = currentEvent.value
	const doctype = event.kind == 'quiz' ? 'LMS Quiz' : 'LMS Assignment'
	call('frappe.client.set_value', {
		doctype,
		name: event.name,
		fieldname: {
			scheduled_date: null,
			scheduled_time: null,
		},
	}).then(() => {
		toast.success(__('Schedule removed'))
		showEventModal.value = false
		quizzes.reload()
		assignments.reload()
	})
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
		if (data && !data.is_moderator && !data.is_instructor && !data.is_evaluator) {
			router.push({ name: 'Courses' })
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
