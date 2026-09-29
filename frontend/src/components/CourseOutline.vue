<template>
	<!-- Compact view (used inside in-page Course Editor sidebar) -->
	<div v-if="inlineSelect" class="p-3 h-full">
		<div
			v-if="!hideHeader && title && (outline.data?.length || allowEdit)"
			class="flex items-center justify-between gap-x-2 mb-4 px-2"
		>
			<div class="text-sm font-semibold text-ink-gray-9">
				{{ __(title) }}
			</div>
			<Button size="sm" v-if="allowEdit" @click="openChapterModal(null, false)">
				<template #prefix>
					<span class="lucide-plus size-4" />
				</template>
				{{ __('Add') }}
			</Button>
		</div>

		<div
			v-if="allowEdit && outline.data && !outline.data.length"
			class="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center text-ink-gray-5 h-full"
		>
			<span class="lucide-book-open size-8" />
			<div class="text-sm">{{ __('No chapters yet') }}</div>
			<Button @click="openChapterModal(null, false)">
				<template #prefix>
					<span class="lucide-plus size-4" />
				</template>
				{{ __('Create chapter') }}
			</Button>
		</div>

		<div v-else>
			<Draggable
				:list="outline.data"
				:disabled="!allowEdit || chapterRenaming"
				item-key="name"
				group="chapters"
				@end="updateChapterOrder"
			>
				<template #item="{ element: chapter, index }">
					<ChapterRow
						:chapter="chapter"
						:index="index + 1"
						:courseName="courseName"
						:allowEdit="allowEdit"
						:inlineSelect="inlineSelect"
						:editorLinks="editorLinks"
						:selectedLessonNumber="selectedLessonNumber"
						:creatingLesson="creatingLessonChapter === chapter.name"
						:collapseKey="collapseKey"
						:forceCollapseState="allCollapsed"
						@select-lesson="(payload) => emit('select-lesson', payload)"
						@edit-chapter="openChapterModal"
						@duplicate-chapter="duplicateChapter"
						@rename-chapter="renameChapter"
						@renaming-change="(v) => (chapterRenaming = v)"
						@delete-chapter="trashChapter"
						@delete-lesson="({ lesson, chapter: chName }) => trashLesson(lesson, chName)"
						@duplicate-lesson="duplicateLesson"
						@move-lesson="updateOutline"
						@create-lesson="openLessonModalForCreate"
						@create-unit="openUnitModalForCreate"
						@edit-lesson="openLessonModalForEdit"
					/>
				</template>
			</Draggable>
		</div>
	</div>

	<!-- Full Open edX Studio Course Outline Layout Styled with Project Brand Palette -->
	<div v-else class="w-full">
		<!-- Top Studio Action Header -->
		<div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-5">
			<div class="flex items-center gap-3">
				<div class="size-8 rounded-lg bg-blue-50 border border-blue-200/80 flex items-center justify-center text-[#123B75] shrink-0">
					<span class="lucide-layout-list size-4" />
				</div>
				<div>
					<div class="flex items-center gap-2">
						<h2 class="text-lg sm:text-xl font-bold text-slate-900 leading-tight">
							{{ __('Curriculum Structure') }}
						</h2>
						<span
							v-if="outline.data?.length"
							class="text-xs font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200/80"
						>
							{{ outline.data.length }} {{ outline.data.length === 1 ? __('Chapter') : __('Chapters') }}
						</span>
					</div>
					<p v-if="allowEdit" class="text-xs text-slate-500 mt-0.5">
						{{ __('Organize chapters, lessons, and interactive unit components') }}
					</p>
				</div>
			</div>
			<div v-if="allowEdit" class="flex flex-wrap items-center gap-2">
				<button
					type="button"
					class="bg-[#132d63] hover:bg-[#0b214d] active:bg-[#081735] text-white font-bold text-xs uppercase px-3.5 py-2 rounded-lg shadow-xs transition-colors flex items-center gap-1.5 cursor-pointer tracking-wider"
					@click="syncOutline"
				>
					<span class="lucide-refresh-cw size-3.5" :class="{ 'animate-spin': outline.loading }" />
					<span>{{ __('Sync') }}</span>
				</button>
				<button
					type="button"
					class="bg-white hover:bg-slate-50 active:bg-slate-100 text-slate-700 border border-slate-200/90 font-bold text-xs uppercase px-3.5 py-2 rounded-lg shadow-2xs transition-colors flex items-center gap-1.5 cursor-pointer tracking-wider"
					@click="toggleCollapseAll"
				>
					<span v-if="allCollapsed" class="lucide-arrow-down size-3.5 text-slate-500" />
					<span v-else class="lucide-arrow-up size-3.5 text-slate-500" />
					<span>{{ allCollapsed ? __('Expand All') : __('Collapse All') }}</span>
				</button>
				<button
					type="button"
					class="bg-[#00a9d6] hover:bg-[#0090b8] active:bg-[#007ba0] text-white font-bold text-xs uppercase px-3.5 py-2 rounded-lg shadow-xs transition-colors flex items-center gap-1.5 cursor-pointer tracking-wider"
					@click="viewLiveCourse"
				>
					<span class="lucide-external-link size-3.5" />
					<span>{{ __('View Live') }}</span>
				</button>
			</div>
		</div>

		<!-- 2-Column Studio Layout -->
		<div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
			<!-- Left Column: Course Outline Tree (Chapters, Lessons, Units) -->
			<div
				class="min-w-0"
				:class="allowEdit ? 'lg:col-span-8 xl:col-span-8' : 'lg:col-span-12 xl:col-span-12'"
			>
				<div
					v-if="allowEdit && outline.data && !outline.data.length"
					class="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center text-slate-500 bg-white rounded-lg border border-slate-200 shadow-xs"
				>
					<span class="lucide-book-open size-10 text-slate-300" />
					<div class="text-base font-bold text-slate-900">{{ __('No chapters yet in this course') }}</div>
					<p class="text-xs text-slate-500 max-w-sm">
						{{ __('Get started by creating your first chapter. You can then add lessons and units inside it.') }}
					</p>
					<button
						type="button"
						class="mt-2 bg-[#132d63] hover:bg-[#0b214d] text-white font-bold text-xs uppercase px-5 py-2.5 rounded-lg shadow-xs transition-colors cursor-pointer"
						@click="openChapterModal(null, false)"
					>
						{{ __('+ Add First Chapter') }}
					</button>
				</div>

				<div v-else>
					<Draggable
						:list="outline.data"
						:disabled="!allowEdit || chapterRenaming"
						item-key="name"
						handle=".drag-handle"
						group="chapters"
						@end="updateChapterOrder"
					>
						<template #item="{ element: chapter, index }">
							<ChapterRow
								:chapter="chapter"
								:index="index + 1"
								:courseName="courseName"
								:allowEdit="allowEdit"
								:inlineSelect="inlineSelect"
								:editorLinks="editorLinks"
								:selectedLessonNumber="selectedLessonNumber"
								:creatingLesson="creatingLessonChapter === chapter.name"
								:collapseKey="collapseKey"
								:forceCollapseState="allCollapsed"
								@select-lesson="(payload) => emit('select-lesson', payload)"
								@edit-chapter="openChapterModal"
								@duplicate-chapter="duplicateChapter"
								@rename-chapter="renameChapter"
								@renaming-change="(v) => (chapterRenaming = v)"
								@delete-chapter="trashChapter"
								@delete-lesson="({ lesson, chapter: chName }) => trashLesson(lesson, chName)"
								@duplicate-lesson="duplicateLesson"
								@move-lesson="updateOutline"
								@create-lesson="openLessonModalForCreate"
								@create-unit="openUnitModalForCreate"
								@edit-lesson="openLessonModalForEdit"
							/>
						</template>
					</Draggable>

					<!-- + NEW CHAPTER bottom button -->
					<button
						v-if="allowEdit"
						type="button"
						class="w-full border-2 border-dashed border-[#132d63]/40 hover:border-[#132d63] text-[#132d63] bg-blue-50/20 hover:bg-blue-50/60 font-bold py-3 px-6 rounded-lg text-xs text-center transition-all uppercase tracking-wider flex items-center justify-center gap-2 mt-3 cursor-pointer"
						@click="openChapterModal(null, false)"
					>
						<span class="lucide-plus size-4 stroke-[2.5]" />
						{{ __('+ Add New Chapter') }}
					</button>
				</div>
			</div>

			<!-- Right Column: Studio Authoring Guide -->
			<aside v-if="allowEdit" class="lg:col-span-4 xl:col-span-4 space-y-4">
				<div class="bg-white rounded-xl border border-slate-200/90 p-4 shadow-xs">
					<div class="flex items-center gap-2 pb-3 mb-3 border-b border-slate-100">
						<span class="lucide-compass size-4 text-[#123B75]" />
						<h3 class="font-bold text-slate-900 text-xs uppercase tracking-wider">
							{{ __('Studio Authoring Guide') }}
						</h3>
					</div>

					<div class="space-y-3.5 text-xs text-slate-600">
						<div class="space-y-1">
							<div class="font-bold text-slate-800 flex items-center gap-1.5">
								<span class="size-1.5 rounded-full bg-[#123B75]" />
								<span>{{ __('Hierarchy & Structure') }}</span>
							</div>
							<p class="text-slate-500 leading-relaxed ps-3">
								{{ __('Chapters contain Lessons, which contain interactive Units. Expand any section to manage sub-elements.') }}
							</p>
						</div>

						<div class="space-y-1 pt-2 border-t border-slate-100">
							<div class="font-bold text-slate-800 flex items-center gap-1.5">
								<span class="size-1.5 rounded-full bg-[#2563EB]" />
								<span>{{ __('Reorganizing Content') }}</span>
							</div>
							<p class="text-slate-500 leading-relaxed ps-3">
								{{ __('Use the grip handles to drag chapters, lessons, or units into your desired sequence.') }}
							</p>
						</div>

						<div class="space-y-1 pt-2 border-t border-slate-100">
							<div class="font-bold text-slate-800 flex items-center gap-1.5">
								<span class="size-1.5 rounded-full bg-[#00a9d6]" />
								<span>{{ __('Release & Visibility') }}</span>
							</div>
							<p class="text-slate-500 leading-relaxed ps-3">
								{{ __('Click the gear icon on any level to configure publication state, release schedules, or grading policy.') }}
							</p>
						</div>
					</div>

					<div class="mt-4 pt-3 border-t border-slate-100 flex flex-col gap-2">
						<button
							type="button"
							class="w-full text-center text-[11px] font-bold text-[#123B75] bg-blue-50/70 hover:bg-blue-100/70 py-2 px-3 rounded-lg border border-blue-200/60 uppercase tracking-wide transition-colors cursor-pointer"
							@click="showGuideInfo('outline')"
						>
							{{ __('Course Outline Help') }}
						</button>
						<button
							type="button"
							class="w-full text-center text-[11px] font-bold text-slate-600 bg-slate-50 hover:bg-slate-100/80 py-2 px-3 rounded-lg border border-slate-200/80 uppercase tracking-wide transition-colors cursor-pointer"
							@click="showGuideInfo('grading')"
						>
							{{ __('Grading Policies Help') }}
						</button>
					</div>
				</div>
			</aside>
		</div>
	</div>

	<!-- Chapter Creation/Edit Modal -->
	<ChapterModal
		v-if="allowEdit && user.data"
		v-model="showChapterModal"
		:course="courseName"
		:chapterDetail="currentChapter"
		:parentChapter="currentParentChapter?.name"
		@created="outline.reload()"
		@updated="outline.reload()"
	/>

	<!-- Lesson & Unit Creation/Edit Modal -->
	<LessonModal
		v-if="allowEdit && user.data && showLessonModal"
		v-model:show="showLessonModal"
		:course="courseName"
		:chapterName="selectedChapterForLesson?.name || ''"
		:lessonIdx="lessonIdxForModal"
		:lessonDetail="selectedLessonDetail"
		:parentLesson="parentLessonForModal?.name || null"
		@created="onLessonOrUnitCreated"
		@updated="outline.reload()"
	/>
</template>

<script setup lang="ts">
import { Button, createResource, toast } from 'frappe-ui'
import { inject, ref, watch, getCurrentInstance } from 'vue'
import { useRouter } from 'vue-router'
import Draggable from 'vuedraggable'

import ChapterModal from '@/components/Modals/ChapterModal.vue'
import LessonModal from '@/components/Modals/LessonModal.vue'
import ChapterRow from '@/components/ChapterRow.vue'
import type {
	OutlineChapter,
	OutlineLesson,
	Resource,
	SessionUser,
} from '@/types'

interface DraggableEvent {
	item: { __draggable_context: { element: OutlineChapter | OutlineLesson } }
	from: { dataset: { chapter: string } }
	to: { dataset: { chapter: string } }
	newIndex: number
}

interface DialogAction {
	label: string
	theme?: string
	variant?: string
	onClick: (close: () => void) => void
}
type DialogFn = (opts: {
	title: string
	message: string
	actions: DialogAction[]
}) => void

const user = inject<SessionUser>('$user')!
const router = useRouter()
const showChapterModal = ref<boolean>(false)
const currentChapter = ref<OutlineChapter | null>(null)
const currentParentChapter = ref<OutlineChapter | null>(null)
const chapterRenaming = ref<boolean>(false)

const showLessonModal = ref<boolean>(false)
const selectedChapterForLesson = ref<OutlineChapter | null>(null)
const parentLessonForModal = ref<OutlineLesson | null>(null)
const selectedLessonDetail = ref<OutlineLesson | null>(null)
const lessonIdxForModal = ref<number>(1)

const allCollapsed = ref<boolean>(false)
const collapseKey = ref<number>(0)

const { $dialog } = getCurrentInstance()!.appContext.config
	.globalProperties as {
	$dialog: DialogFn
}

const emit = defineEmits<{
	'select-lesson': [{ chapterNumber: string; lessonNumber: string; number?: string }]
	'lesson-deleted': [{ lesson: string }]
	'chapter-deleted': [{ chapter: string }]
	'unit-created': [{ name: string; chapter: OutlineChapter; parentLesson: OutlineLesson }]
}>()

const creatingLessonChapter = ref<string>('')

const props = withDefaults(
	defineProps<{
		courseName: string
		showOutline?: boolean
		title?: string
		allowEdit?: boolean
		getProgress?: boolean
		completedLesson?: string | null
		inlineSelect?: boolean
		editorLinks?: boolean
		selectedLessonNumber?: string
		hideHeader?: boolean
	}>(),
	{
		showOutline: false,
		title: '',
		allowEdit: false,
		getProgress: false,
		inlineSelect: false,
		editorLinks: false,
		selectedLessonNumber: '',
		completedLesson: null,
		hideHeader: false,
	}
)

defineExpose({ openChapterModal, openUnitModalForCreate, outline: () => outline })

const outline = createResource({
	url: 'lms.lms.utils.get_course_outline',
	cache: ['course_outline', props.courseName],
	makeParams() {
		return { course: props.courseName, progress: props.getProgress }
	},
	auto: true,
}) as Resource<OutlineChapter[] | null>

watch(
	() => props.courseName,
	() => outline.reload()
)

watch(
	() => props.completedLesson,
	(lessonName) => {
		if (!lessonName || !outline.data) return
		for (const chapter of outline.data) {
			const found = chapter.lessons?.find((l) => l.name === lessonName)
			if (found) {
				found.is_complete = true
				break
			}
		}
	}
)

function toggleCollapseAll() {
	allCollapsed.value = !allCollapsed.value
	collapseKey.value++
}

function syncOutline() {
	outline.reload().then(() => {
		toast.success(__('Course outline synchronized successfully'))
	})
}

function viewLiveCourse() {
	const firstLesson = (outline.data ?? [])
		.flatMap((c) => c.lessons ?? [])
		.find((l) => l.number)
	if (firstLesson) {
		const [chapterNumber, lessonNumber] = firstLesson.number.split('-')
		router.push({
			name: 'Lesson',
			params: { courseName: props.courseName, chapterNumber, lessonNumber },
			query: { studentView: 1 },
		})
	} else {
		router.push({
			name: 'CourseDetail',
			params: { courseName: props.courseName },
		})
	}
}

function showGuideInfo(type: 'outline' | 'grading') {
	if (type === 'outline') {
		$dialog({
			title: __('About Course Organization'),
			message: __(
				'The outline is organized into three levels: Chapters, Lessons, and Units. You can drag and drop items to reorder them at any time.'
			),
			actions: [{ label: __('Close'), onClick(close) { close() } }],
		})
	} else {
		$dialog({
			title: __('Grading Policy Settings'),
			message: __(
				'Configure individual lessons to designate them as graded assessments, homework, or exams, and assign due dates for learner submissions.'
			),
			actions: [{ label: __('Close'), onClick(close) { close() } }],
		})
	}
}

const duplicateChapterResource = createResource({
	url: 'lms.lms.api.upsert_chapter',
	makeParams(chapter: OutlineChapter) {
		return {
			title: `${chapter.title} (Copy)`,
			course: props.courseName,
			is_scorm_package: chapter.is_scorm_package ?? 0,
			scorm_package: chapter.scorm_package ?? null,
			is_group: chapter.is_group ?? 0,
			parent_chapter: chapter.parent_chapter ?? null,
		}
	},
	onSuccess() {
		outline.reload()
		toast.success(__('Chapter duplicated successfully'))
	},
	onError(err: unknown) {
		toast.error(errorMessage(err as string | { messages?: string[] }))
	},
})

function duplicateChapter(chapter: OutlineChapter) {
	duplicateChapterResource.submit(chapter)
}

function duplicateLesson(payload: { lesson: OutlineLesson; chapter: OutlineChapter }) {
	creatingLessonChapter.value = payload.chapter.name
	addLesson.submit(
		{ chapter: payload.chapter.name, parent_lesson: payload.lesson.parent_lesson || undefined },
		{
			onSuccess() {
				creatingLessonChapter.value = ''
				outline.reload().then(() => {
					toast.success(__('Item duplicated successfully'))
				})
			},
			onError(err: unknown) {
				creatingLessonChapter.value = ''
				toast.error(errorMessage(err as string | { messages?: string[] }))
			},
		}
	)
}

const deleteLesson = createResource({
	url: 'lms.lms.api.delete_lesson',
	makeParams(values: { lesson: string; chapter: string }) {
		return values
	},
	onSuccess() {
		outline.reload()
		toast.success(__('Item deleted successfully'))
	},
	onError(err: { messages?: string[] } | string) {
		toast.error(
			typeof err === 'string' ? err : err.messages?.[0] ?? __('Error')
		)
	},
})

const updateLessonIndex = createResource({
	url: 'lms.lms.api.update_lesson_index',
	makeParams(values: {
		lesson: string
		sourceChapter: string
		targetChapter: string
		idx: number
	}) {
		return values
	},
	onSuccess() {
		outline.reload()
		toast.success(__('Moved successfully'))
	},
})

const updateChapterIndex = createResource({
	url: 'lms.lms.api.update_chapter_index',
	makeParams(values: { chapter: string; course: string; idx: number }) {
		return values
	},
	onSuccess() {
		outline.reload()
		toast.success(__('Chapter moved successfully'))
	},
})

const deleteChapter = createResource({
	url: 'lms.lms.api.delete_chapter',
	makeParams(values: { chapter: string }) {
		return values
	},
	onSuccess() {
		outline.reload()
		toast.success(__('Chapter deleted successfully'))
	},
	onError(err: { messages?: string[] } | string) {
		toast.error(
			typeof err === 'string' ? err : err.messages?.[0] ?? __('Error')
		)
	},
})

const renameChapterResource = createResource({
	url: 'lms.lms.api.upsert_chapter',
	makeParams(values: { chapter: OutlineChapter; title: string }) {
		return {
			name: values.chapter.name,
			title: values.title,
			course: props.courseName,
			is_scorm_package: values.chapter.is_scorm_package ?? 0,
			scorm_package: values.chapter.scorm_package ?? null,
		}
	},
	onSuccess() {
		outline.reload()
		toast.success(__('Chapter renamed successfully'))
	},
	onError(err: { messages?: string[] } | string) {
		outline.reload()
		toast.error(typeof err === 'string' ? err : err.messages?.[0] ?? 'Error')
	},
})

function renameChapter(payload: { chapter: OutlineChapter; title: string }) {
	renameChapterResource.submit(payload)
}

const errorMessage = (err: { messages?: string[] } | string): string =>
	typeof err === 'string' ? err : err.messages?.[0] ?? 'Error'

const addLesson = createResource({
	url: 'lms.lms.api.create_lesson',
	makeParams(values: { chapter: string; parent_lesson?: string }) {
		return values
	},
})

function openLessonModalForCreate(payload: { chapter: OutlineChapter; lessonIdx: number }) {
	selectedChapterForLesson.value = payload.chapter
	parentLessonForModal.value = null
	selectedLessonDetail.value = null
	lessonIdxForModal.value = payload.lessonIdx
	showLessonModal.value = true
}

function onLessonOrUnitCreated(payload: { name: string; number: string }) {
	const createdParentLesson = parentLessonForModal.value
	const createdChapter = selectedChapterForLesson.value
	outline.reload().then(() => {
		if (createdParentLesson && createdChapter) {
			emit('unit-created', {
				name: payload.name,
				chapter: createdChapter,
				parentLesson: createdParentLesson,
			})
		}
	})
}

function openUnitModalForCreate(payload: {
	chapter: OutlineChapter
	parentLesson: OutlineLesson
	lessonIdx: number
}) {
	selectedChapterForLesson.value = payload.chapter
	parentLessonForModal.value = payload.parentLesson
	selectedLessonDetail.value = null
	lessonIdxForModal.value = payload.lessonIdx
	showLessonModal.value = true
}

function openLessonModalForEdit(payload: { lesson: OutlineLesson; chapter: OutlineChapter }) {
	selectedChapterForLesson.value = payload.chapter
	selectedLessonDetail.value = payload.lesson
	parentLessonForModal.value = payload.lesson.parent_lesson
		? ({ name: payload.lesson.parent_lesson } as OutlineLesson)
		: null
	lessonIdxForModal.value = 1
	showLessonModal.value = true
}

function trashLesson(lessonName: string, chapterName: string) {
	$dialog({
		title: __('Delete this item?'),
		message: __(
			'Deleting this item will permanently remove it from the course. This action cannot be undone. Are you sure you want to continue?'
		),
		actions: [
			{
				label: __('Delete'),
				theme: 'red',
				variant: 'solid',
				onClick(close) {
					deleteLesson.submit(
						{ lesson: lessonName, chapter: chapterName },
						{ onSuccess: () => emit('lesson-deleted', { lesson: lessonName }) }
					)
					close()
				},
			},
		],
	})
}

function trashChapter(chapterName: string) {
	$dialog({
		title: __('Delete this chapter?'),
		message: __(
			'Deleting this chapter will also delete all its lessons and units and permanently remove it from the course. This action cannot be undone. Are you sure you want to continue?'
		),
		actions: [
			{
				label: __('Delete'),
				theme: 'red',
				variant: 'solid',
				onClick(close) {
					deleteChapter.submit(
						{ chapter: chapterName },
						{
							onSuccess: () =>
								emit('chapter-deleted', { chapter: chapterName }),
						}
					)
					close()
				},
			},
		],
	})
}

function openChapterModal(chapter: OutlineChapter | null = null, asSubChapter: boolean = false) {
	if (asSubChapter) {
		currentChapter.value = null
		currentParentChapter.value = chapter
	} else {
		currentChapter.value = chapter
		currentParentChapter.value = null
	}
	showChapterModal.value = true
}

function updateOutline(e: DraggableEvent) {
	updateLessonIndex.submit({
		lesson: e.item.__draggable_context.element.name,
		sourceChapter: e.from.dataset.chapter,
		targetChapter: e.to.dataset.chapter,
		idx: e.newIndex,
	})
}

function updateChapterOrder(e: DraggableEvent) {
	updateChapterIndex.submit({
		chapter: e.item.__draggable_context.element.name,
		course: props.courseName,
		idx: e.newIndex,
	})
}
</script>
