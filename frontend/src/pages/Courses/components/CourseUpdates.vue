<template>
	<section class="space-y-4">
		<div class="flex items-center justify-between gap-4">
			<h2 class="text-3xl-semibold text-ink-gray-9">
				{{ __('Updates & Announcements') }}
			</h2>
			<Button
				v-if="canManage"
				variant="outline"
				size="sm"
				:label="__('New update')"
				@click="openCreate"
			>
				<template #prefix>
					<span class="lucide-plus size-4" />
				</template>
			</Button>
		</div>

		<div v-if="updates.loading && !updates.data" class="space-y-3">
			<SkeletonLoader v-for="n in 2" :key="n" variant="list" :count="2" />
		</div>

		<div
			v-else-if="!updates.data?.length"
			class="rounded-md border border-dashed border-outline-gray-2 px-4 py-8 text-center text-ink-gray-6"
		>
			{{ __('No updates have been posted for this course yet.') }}
		</div>

		<ul v-else class="space-y-3">
			<li
				v-for="update in updates.data"
				:key="update.name"
				class="rounded-md border bg-surface-elevation-1 p-4"
				:class="
					update.pinned ? 'border-outline-gray-3' : 'border-outline-gray-2'
				"
			>
				<div class="flex items-start justify-between gap-3">
					<div class="min-w-0">
						<div class="flex flex-wrap items-center gap-x-2 gap-y-1">
							<h3 class="text-base-medium text-ink-gray-9">
								{{ update.title }}
							</h3>
							<Badge v-if="update.pinned" theme="orange">
								<span class="lucide-pin size-3" />
								{{ __('Pinned') }}
							</Badge>
						</div>
						<div
							class="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-ink-gray-6"
						>
							<span class="flex items-center gap-1">
								<Avatar :label="update.sender_full_name" size="sm" />
								{{ update.sender_full_name }}
							</span>
							<span class="lucide-dot size-3" />
							<span>{{ timeAgo(update.published_on || update.creation) }}</span>
						</div>
					</div>
					<div v-if="canManage" class="flex shrink-0 items-center gap-1">
						<Button
							variant="ghost"
							size="sm"
							:label="__('Edit')"
							@click="openEdit(update)"
						>
							<template #icon>
								<span class="lucide-pencil size-4" />
							</template>
						</Button>
						<Button
							variant="ghost"
							size="sm"
							:label="__('Delete')"
							@click="openDelete(update)"
						>
							<template #icon>
								<span class="lucide-trash-2 size-4" />
							</template>
						</Button>
					</div>
				</div>
				<div
					v-if="update.message"
					class="prose prose-sm mt-3 max-w-none text-ink-gray-8"
					v-html="sanitizeRichHTML(update.message)"
				></div>
			</li>
		</ul>

		<CourseUpdateModal
			v-model="showModal"
			:course="courseName"
			:update="editing"
			@saved="onSaved"
		/>
	</section>
</template>
<script setup lang="ts">
import { Avatar, Badge, Button, createResource, toast } from 'frappe-ui'
import { getCurrentInstance, ref } from 'vue'
import type { Resource } from '@/types'
import { timeAgo } from '@/utils'
import { sanitizeRichHTML } from '@/utils/sanitizeRichHTML'
import SkeletonLoader from '@/components/SkeletonLoader.vue'
import CourseUpdateModal from '@/pages/Courses/components/CourseUpdateModal.vue'

interface CourseUpdate {
	name: string
	title: string
	message: string
	pinned: 0 | 1
	published_on?: string
	creation: string
	owner: string
	sender_full_name?: string
}

const props = defineProps<{
	courseName: string
	canManage?: boolean
}>()

const app = getCurrentInstance()!
const { $dialog } = app.appContext.config.globalProperties as {
	$dialog: (opts: {
		title: string
		message: string
		actions: {
			label: string
			theme?: string
			variant?: string
			onClick: (close: () => void) => void
		}[]
	}) => void
}

const showModal = ref(false)
const editing = ref<CourseUpdate | null>(null)

const updates = createResource({
	url: 'lms.lms.api.get_course_updates',
	makeParams() {
		return { course: props.courseName }
	},
	auto: true,
	cache: ['course-updates', props.courseName],
}) as Resource<CourseUpdate[] | null>

const openCreate = () => {
	editing.value = null
	showModal.value = true
}

const openEdit = (update: CourseUpdate) => {
	editing.value = update
	showModal.value = true
}

const deleteUpdate = createResource({
	url: 'lms.lms.api.delete_course_update',
	onSuccess() {
		toast.success(__('Course update deleted'))
		updates.reload()
	},
	onError(err: { messages?: string[] } | string) {
		const msg =
			typeof err === 'string'
				? err
				: err.messages?.[0] ?? __('Could not delete update')
		toast.error(msg)
	},
})

const openDelete = (update: CourseUpdate) => {
	$dialog({
		title: __('Delete update'),
		message: __('Delete this update? This cannot be undone.'),
		actions: [
			{
				label: __('Delete'),
				theme: 'red',
				variant: 'solid',
				onClick(close) {
					deleteUpdate.submit({ name: update.name })
					close()
				},
			},
		],
	})
}

const onSaved = () => {
	updates.reload()
}
</script>