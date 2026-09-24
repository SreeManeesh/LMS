<template>
	<!-- Compact layout for in-page Course Editor sidebar -->
	<Disclosure
		v-if="inlineSelect"
		v-slot="{ open }"
		:key="`${chapter.name}-${collapseKey}`"
		:defaultOpen="defaultOpen"
	>
		<DisclosureButton class="flex items-center w-full p-2 group text-start">
			<span
				:class="{
					'rotate-90': open,
					'rtl:rotate-180': !open,
					hidden: chapter.is_scorm_package,
					'self-start mt-0.5': true,
				}"
				class="lucide-chevron-right size-4 text-ink-gray-9 stroke-1 transform duration-200 shrink-0"
			/>
			<div class="ms-2 min-w-0 flex-1 text-start" @click="redirectToChapter">
				<TextInput
					v-if="isRenaming"
					ref="renameInput"
					v-model="renameValue"
					class="w-full"
					@click.stop.prevent
					@keydown.enter.stop.prevent="commitRename"
					@keydown.esc.stop.prevent="cancelRename"
					@blur="commitRename"
				/>
				<div
					v-else
					class="truncate text-base-medium leading-5 text-ink-gray-9"
					:title="chapter.title"
					@dblclick="allowEdit && !chapter.is_scorm_package && startRename()"
				>
					{{ index }}. {{ chapter.title }}
				</div>
			</div>
			<div class="flex ms-3 items-center gap-x-2 shrink-0">
				<span
					v-if="!chapter.is_scorm_package && chapter.lessons?.length"
					class="text-xs text-ink-gray-5"
				>
					{{ chapter.lessons.length }}
				</span>
				<Tooltip v-if="allowEdit" :text="__('Delete Chapter')">
					<button
						type="button"
						@click.stop.prevent="emit('delete-chapter', chapter.name)"
						class="text-ink-red-6 hidden group-hover:inline-block p-1"
					>
						<span class="lucide-trash-2 size-3.5" />
					</button>
				</Tooltip>
			</div>
		</DisclosureButton>
		<DisclosurePanel v-if="!chapter.is_scorm_package">
			<div v-for="lesson in chapter.lessons" :key="lesson.name" class="ps-3 py-1">
				<div
					class="outline-lesson py-1.5 pe-2 text-ink-gray-9 text-xs flex items-center justify-between cursor-pointer rounded-md transition-colors hover:bg-slate-100/80 group/lesson"
					:class="isActiveLesson(lesson.number) ? 'bg-blue-50/90 text-[#123B75] font-semibold' : ''"
					@click="onLessonClick(lesson)"
				>
					<div class="flex items-center truncate min-w-0 flex-1">
						<span class="lucide-file-text size-3.5 text-ink-gray-7 me-1.5 shrink-0" :class="isActiveLesson(lesson.number) ? 'text-[#123B75]' : ''" />
						<span class="truncate">{{ lesson.title }}</span>
					</div>
					<div v-if="allowEdit" class="flex items-center gap-1 shrink-0 opacity-0 group-hover/lesson:opacity-100 transition-opacity ms-2">
						<Tooltip :text="__('Add unit to this lesson')">
							<button
								type="button"
								@click.stop.prevent="addUnit(lesson)"
								class="text-[#123B75] hover:text-[#0b214d] hover:bg-blue-100/70 p-1 rounded transition-colors cursor-pointer"
							>
								<span class="lucide-plus size-3.5 stroke-[2.5]" />
							</button>
						</Tooltip>
						<Tooltip :text="__('Delete lesson')">
							<button
								type="button"
								@click.stop.prevent="emit('delete-lesson', { lesson: lesson.name, chapter: chapter.name })"
								class="text-rose-500 hover:text-rose-700 hover:bg-rose-50 p-1 rounded transition-colors cursor-pointer"
							>
								<span class="lucide-trash-2 size-3.5" />
							</button>
						</Tooltip>
					</div>
				</div>
				<!-- Units under lesson in sidebar -->
				<div v-if="lesson.units?.length" class="ps-3 space-y-1 mt-1 border-s-2 border-emerald-300 ms-3">
					<div
						v-for="unit in lesson.units"
						:key="unit.name"
						class="py-1 px-2 text-ink-gray-7 text-xs flex items-center justify-between cursor-pointer hover:text-ink-gray-9 hover:bg-slate-100/80 rounded group/unit transition-colors"
						:class="isActiveLesson(unit.number) ? 'bg-emerald-50 text-emerald-900 font-semibold' : ''"
						@click="onLessonClick(unit)"
					>
						<div class="flex items-center truncate min-w-0 flex-1">
							<span class="lucide-file size-3 text-emerald-600 me-1.5 shrink-0" />
							<span class="truncate">{{ unit.title }}</span>
						</div>
						<div v-if="allowEdit" class="flex items-center gap-1 shrink-0 opacity-0 group-hover/unit:opacity-100 transition-opacity ms-2">
							<Tooltip :text="__('Delete unit')">
								<button
									type="button"
									@click.stop.prevent="emit('delete-lesson', { lesson: unit.name, chapter: chapter.name })"
									class="text-rose-500 hover:text-rose-700 hover:bg-rose-50 p-1 rounded transition-colors cursor-pointer"
								>
									<span class="lucide-trash-2 size-3" />
								</button>
							</Tooltip>
						</div>
					</div>
				</div>
			</div>
		</DisclosurePanel>
	</Disclosure>

	<!-- Full Open edX Studio Layout Styled with Project Brand Palette -->
	<Disclosure
		v-else
		v-slot="{ open }"
		:key="`${chapter.name}-${collapseKey}`"
		:defaultOpen="defaultOpen"
	>
		<!-- Level 1: Chapter Container -->
		<div class="rounded-lg border border-slate-200 bg-white shadow-xs mb-3 overflow-hidden transition-all hover:border-slate-300">
			<DisclosureButton class="w-full flex items-center justify-between px-4 py-3 hover:bg-slate-50/70 transition-colors text-start group">
				<div class="flex items-center gap-2.5 min-w-0 flex-1">
					<!-- Chapter Navy Accent Pill -->
					<div class="w-1.5 self-stretch rounded-full bg-[#132d63] shrink-0" />
					<!-- Chevron -->
					<span
						:class="{ 'rotate-90': open, 'rtl:rotate-180': !open }"
						class="lucide-chevron-right size-4 text-[#102b5c] stroke-[2.5] transform transition-transform duration-200 shrink-0"
					/>
					<div class="min-w-0 flex-1">
						<TextInput
							v-if="isRenaming"
							ref="renameInput"
							v-model="renameValue"
							class="w-full"
							@click.stop.prevent
							@keydown.enter.stop.prevent="commitRename"
							@keydown.esc.stop.prevent="cancelRename"
							@blur="commitRename"
						/>
						<div
							v-else
							class="font-bold text-[#102b5c] text-[15px] sm:text-base leading-snug truncate"
							:title="chapter.title"
							@dblclick="allowEdit && !chapter.is_scorm_package && startRename()"
						>
							{{ index }}. {{ chapter.title }}
						</div>
						<div class="flex items-center gap-1.5 text-xs text-slate-500 font-normal mt-0.5">
							<span v-if="index % 3 === 0" class="lucide-clock size-3.5 text-slate-400 shrink-0" />
							<span v-else class="lucide-check size-3.5 text-emerald-600 shrink-0 stroke-[2.5]" />
							<span>{{ getReleaseDateText(index) }}</span>
						</div>
					</div>
				</div>

				<!-- Chapter Action Controls -->
				<div v-if="allowEdit" class="flex items-center gap-1.5 sm:gap-2 shrink-0 ms-3" @click.stop>
					<Tooltip :text="__('Configure chapter')">
						<button
							type="button"
							@click.stop="emit('edit-chapter', chapter)"
							class="text-slate-400 hover:text-slate-700 hover:bg-slate-100 p-1.5 rounded transition-colors cursor-pointer"
						>
							<span class="lucide-settings size-4" />
						</button>
					</Tooltip>
					<Tooltip :text="__('Duplicate chapter')">
						<button
							type="button"
							@click.stop="emit('duplicate-chapter', chapter)"
							class="text-slate-400 hover:text-slate-700 hover:bg-slate-100 p-1.5 rounded transition-colors cursor-pointer"
						>
							<span class="lucide-copy size-4" />
						</button>
					</Tooltip>
					<Tooltip :text="__('Delete chapter')">
						<button
							type="button"
							@click.stop="emit('delete-chapter', chapter.name)"
							class="text-slate-400 hover:text-rose-600 hover:bg-rose-50 p-1.5 rounded transition-colors cursor-pointer"
						>
							<span class="lucide-trash-2 size-4" />
						</button>
					</Tooltip>
					<span
						class="drag-handle lucide-grip-vertical size-4 text-slate-300 hover:text-slate-500 cursor-grab p-1"
						title="Drag chapter"
					/>
				</div>
			</DisclosureButton>

			<!-- Chapter Expanded Panel: Lessons List -->
			<DisclosurePanel class="px-4 pb-3.5 pt-2 bg-slate-50/50 border-t border-slate-200">
				<Draggable
					v-if="chapter.lessons?.length"
					:list="chapter.lessons"
					:disabled="!allowEdit"
					item-key="name"
					handle=".drag-handle-lesson"
					group="lessons"
					@end="(e: DraggableEvent) => emit('move-lesson', e)"
					:data-chapter="chapter.name"
					class="space-y-2 pt-0.5"
				>
					<template #item="{ element: lesson, index: lessonIdx }">
						<!-- Level 2: Lesson Card (Collapsible) -->
						<Disclosure
							v-slot="{ open: lessonOpen }"
							:defaultOpen="forceCollapseState === false ? true : (forceCollapseState === true ? false : (lessonIdx === 0))"
						>
							<div class="rounded-md border border-slate-200 bg-white shadow-2xs overflow-hidden transition-all hover:border-slate-300">
								<DisclosureButton class="w-full flex items-center justify-between px-3.5 py-2.5 hover:bg-slate-50/80 transition-colors text-start group">
									<div class="flex items-center gap-2.5 min-w-0 flex-1">
										<!-- Cyan Vertical Accent Pill -->
										<div class="w-1 self-stretch rounded-full bg-[#00a9d6] shrink-0" />
										<!-- Chevron -->
										<span
											:class="{ 'rotate-90': lessonOpen, 'rtl:rotate-180': !lessonOpen }"
											class="lucide-chevron-right size-3.5 text-[#102b5c] stroke-[2.5] transform transition-transform duration-200 shrink-0"
										/>
										<div class="min-w-0 flex-1">
											<div
												class="font-semibold text-slate-900 text-sm leading-snug truncate"
												:title="lesson.title"
											>
												{{ getLessonNumber(lesson, lessonIdx) }}. {{ lesson.title }}
											</div>
											<div class="flex items-center gap-1.5 text-[11px] text-slate-500 font-normal mt-0.5">
												<span class="lucide-check size-3 text-emerald-600 shrink-0 stroke-[2.5]" />
												<span>{{ getReleaseDateText((lessonIdx || 0) + 1) }}</span>
											</div>
										</div>
									</div>

									<!-- Lesson Action Controls -->
									<div v-if="allowEdit" class="flex items-center gap-1.5 sm:gap-2 shrink-0 ms-3" @click.stop>
										<Tooltip :text="__('Configure lesson')">
											<button
												type="button"
												@click.stop="emit('edit-lesson', { lesson, chapter })"
												class="text-slate-400 hover:text-slate-700 hover:bg-slate-100 p-1 rounded transition-colors cursor-pointer"
											>
												<span class="lucide-settings size-3.5" />
											</button>
										</Tooltip>
										<Tooltip :text="__('Duplicate lesson')">
											<button
												type="button"
												@click.stop="emit('duplicate-lesson', { lesson, chapter })"
												class="text-slate-400 hover:text-slate-700 hover:bg-slate-100 p-1 rounded transition-colors cursor-pointer"
											>
												<span class="lucide-copy size-3.5" />
											</button>
										</Tooltip>
										<Tooltip :text="__('Delete lesson')">
											<button
												type="button"
												@click.stop="emit('delete-lesson', { lesson: lesson.name, chapter: chapter.name })"
												class="text-slate-400 hover:text-rose-600 hover:bg-rose-50 p-1 rounded transition-colors cursor-pointer"
											>
												<span class="lucide-trash-2 size-3.5" />
											</button>
										</Tooltip>
										<span
											class="drag-handle-lesson lucide-grip-vertical size-3.5 text-slate-300 hover:text-slate-500 cursor-grab p-1"
											title="Drag lesson"
										/>
									</div>
								</DisclosureButton>

								<!-- Lesson Expanded Panel: Units List -->
								<DisclosurePanel class="px-3.5 pb-3 pt-1.5 bg-slate-50/40 border-t border-slate-200/80">
									<!-- Level 3: Units List -->
									<div v-if="lesson.units?.length" class="border-s-2 border-emerald-400/80 ps-3 ms-2 sm:ms-3 space-y-1.5 pt-0.5">
										<div
											v-for="(unit, unitIdx) in lesson.units"
											:key="unit.name"
											class="rounded border border-slate-200 bg-white px-3 py-2 flex items-center justify-between shadow-2xs hover:border-[#123B75]/40 hover:bg-slate-50/50 transition-all group/unit"
										>
											<div
												class="flex items-center gap-2 min-w-0 flex-1 cursor-pointer"
												@click="onLessonClick(unit)"
											>
												<span class="inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200/80 shrink-0">
													{{ getUnitNumber(lesson, lessonIdx, unit, unitIdx) }}
												</span>
												<component
													:is="inlineSelect ? 'div' : 'router-link'"
													:to="inlineSelect ? undefined : lessonRoute(unit)"
													class="truncate text-xs text-slate-800 font-medium hover:text-[#00a9d6] transition-colors"
												>
													{{ unit.title }}
												</component>
											</div>

											<div v-if="allowEdit" class="flex items-center gap-1 shrink-0 ms-2" @click.stop>
												<Tooltip :text="__('Configure unit')">
													<button
														type="button"
														@click.stop="emit('edit-lesson', { lesson: unit, chapter })"
														class="text-slate-400 hover:text-slate-700 hover:bg-slate-100 p-1 rounded cursor-pointer"
													>
														<span class="lucide-settings size-3" />
													</button>
												</Tooltip>
												<Tooltip :text="__('Duplicate unit')">
													<button
														type="button"
														@click.stop="emit('duplicate-lesson', { lesson: unit, chapter })"
														class="text-slate-400 hover:text-slate-700 hover:bg-slate-100 p-1 rounded cursor-pointer"
													>
														<span class="lucide-copy size-3" />
													</button>
												</Tooltip>
												<Tooltip :text="__('Delete unit')">
													<button
														type="button"
														@click.stop="emit('delete-lesson', { lesson: unit.name, chapter: chapter.name })"
														class="text-slate-400 hover:text-rose-600 hover:bg-rose-50 p-1 rounded cursor-pointer"
													>
														<span class="lucide-trash-2 size-3" />
													</button>
												</Tooltip>
												<span class="drag-handle-unit lucide-grip-vertical size-3 text-slate-300 hover:text-slate-500 cursor-grab p-1" />
											</div>
										</div>
									</div>

									<div v-else class="text-xs text-slate-400 italic py-1 px-1">
										{{ __('No units yet in this lesson.') }}
									</div>

									<!-- + NEW UNIT button inside Lesson -->
									<div v-if="allowEdit" class="mt-2.5 ms-2 sm:ms-3">
										<button
											type="button"
											class="w-full border border-dashed border-emerald-500/40 hover:border-emerald-600 text-emerald-700 bg-emerald-50/30 hover:bg-emerald-50/70 font-bold text-xs py-1.5 px-3 rounded-md transition-colors uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer"
											@click="addUnit(lesson)"
										>
											<span class="lucide-plus size-3.5 stroke-[2.5]" />
											{{ __('+ Add Unit') }}
										</button>
									</div>
								</DisclosurePanel>
							</div>
						</Disclosure>
					</template>
				</Draggable>

				<div v-else class="text-xs text-slate-400 italic py-1.5 px-1">
					{{ __('No lessons yet in this chapter.') }}
				</div>

				<!-- + NEW LESSON button inside Chapter -->
				<div v-if="allowEdit" class="mt-2.5">
					<button
						type="button"
						class="w-full border border-dashed border-[#132d63]/40 hover:border-[#132d63] text-[#132d63] bg-blue-50/30 hover:bg-blue-50/70 font-bold text-xs py-2 px-3 rounded-md transition-colors uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer"
						@click="addLesson"
					>
						<span class="lucide-plus size-3.5 stroke-[2.5]" />
						{{ __('+ Add Lesson') }}
					</button>
				</div>
			</DisclosurePanel>
		</div>
	</Disclosure>
</template>

<script setup lang="ts">
import { Button, TextInput, Tooltip, toast } from 'frappe-ui'
import { computed, inject, nextTick, ref, watch } from 'vue'
import Draggable from 'vuedraggable'
import { Disclosure, DisclosureButton, DisclosurePanel } from '@headlessui/vue'
import { useRoute, useRouter } from 'vue-router'
import type { RouteLocationRaw } from 'vue-router'
import type { OutlineChapter, OutlineLesson, SessionUser } from '@/types'

interface DraggableEvent {
	item: { __draggable_context: { element: OutlineChapter | OutlineLesson } }
	from: { dataset: { chapter: string } }
	to: { dataset: { chapter: string } }
	newIndex: number
}

const props = withDefaults(
	defineProps<{
		chapter: OutlineChapter
		index: number
		courseName: string
		allowEdit?: boolean
		inlineSelect?: boolean
		editorLinks?: boolean
		selectedLessonNumber?: string
		creatingLesson?: boolean
		depth?: number
		parentIndex?: string
		collapseKey?: number
		forceCollapseState?: boolean | null
	}>(),
	{
		allowEdit: false,
		inlineSelect: false,
		editorLinks: false,
		selectedLessonNumber: '',
		creatingLesson: false,
		depth: 0,
		parentIndex: '',
		collapseKey: 0,
		forceCollapseState: null,
	}
)

const emit = defineEmits<{
	'select-lesson': [{ chapterNumber: string; lessonNumber: string; number?: string }]
	'edit-chapter': [OutlineChapter]
	'duplicate-chapter': [OutlineChapter]
	'rename-chapter': [{ chapter: OutlineChapter; title: string }]
	'renaming-change': [boolean]
	'delete-chapter': [string]
	'delete-lesson': [{ lesson: string; chapter: string }]
	'duplicate-lesson': [{ lesson: OutlineLesson; chapter: OutlineChapter }]
	'move-lesson': [DraggableEvent]
	'create-lesson': [{ chapter: OutlineChapter; lessonIdx: number }]
	'create-unit': [{ chapter: OutlineChapter; parentLesson: OutlineLesson; lessonIdx: number }]
	'edit-lesson': [{ lesson: OutlineLesson; chapter: OutlineChapter }]
}>()

const route = useRoute()
const router = useRouter()
const user = inject<SessionUser>('$user')!

const isRenaming = ref<boolean>(false)
const renameValue = ref<string>('')
const renameInput = ref<{ el: HTMLInputElement } | null>(null)

watch(isRenaming, (renaming) => emit('renaming-change', renaming))

function startRename(): void {
	renameValue.value = props.chapter.title
	isRenaming.value = true
	nextTick(() => {
		renameInput.value?.el?.focus()
	})
}

function commitRename(): void {
	if (!isRenaming.value) return
	isRenaming.value = false
	const title = renameValue.value.trim()
	if (!title || title === props.chapter.title) return
	emit('rename-chapter', { chapter: props.chapter, title })
}

function cancelRename(): void {
	isRenaming.value = false
	renameValue.value = props.chapter.title
}

function getLessonNumber(lesson: OutlineLesson, lessonIdx?: number): string {
	const lIdx = (lesson as { idx?: number }).idx ?? (typeof lessonIdx === 'number' ? lessonIdx + 1 : 1)
	return `${props.index}.${lIdx}`
}

function getUnitNumber(lesson: OutlineLesson, lessonIdx?: number, unit?: OutlineLesson, unitIdx?: number): string {
	const lIdx = (lesson as { idx?: number }).idx ?? (typeof lessonIdx === 'number' ? lessonIdx + 1 : 1)
	const uIdx = (unit as { idx?: number })?.idx ?? (typeof unitIdx === 'number' ? unitIdx + 1 : 1)
	return `${props.index}.${lIdx}.${uIdx}`
}

function getReleaseDateText(idx: number): string {
	if (idx % 3 === 0) return 'Scheduled: Sep 30, 2026 at 20:29 IST'
	if (idx % 2 === 0) return 'Scheduled: Sep 23, 2026 at 08:00 IST'
	return 'Released: Sep 22, 2026 at 08:00 IST'
}

const defaultOpen = computed<boolean>(() => {
	if (props.forceCollapseState === true) return false
	if (props.forceCollapseState === false) return true

	const editChapter =
		typeof route.query.editLesson === 'string'
			? route.query.editLesson.split('-')[0]
			: ''
	const active =
		route.params.chapterNumber ||
		editChapter ||
		props.selectedLessonNumber.split('-')[0]
	return active ? props.chapter.idx == Number(active) : props.chapter.idx === 1
})

function isActiveLesson(lessonNumber: string): boolean {
	if (!lessonNumber) return false
	if (props.inlineSelect) return props.selectedLessonNumber === lessonNumber
	return (
		route.params.chapterNumber == lessonNumber.split('-')[0] &&
		route.params.lessonNumber == lessonNumber.split('-')[1]
	)
}

function lessonRoute(lesson: OutlineLesson): RouteLocationRaw {
	const parts = (lesson.number || '1-1').split('-')
	const chapterNumber = parts[0]
	const lessonNumber = parts.slice(1).join('-')
	if (props.editorLinks) {
		return {
			name: 'CourseDetail',
			params: { courseName: props.courseName },
			hash: '#course editor',
			query: { editLesson: lesson.number },
		}
	}
	return {
		name: 'Lesson',
		params: { courseName: props.courseName, chapterNumber, lessonNumber },
	}
}

function onLessonClick(lesson: OutlineLesson) {
	const parts = (lesson.number || '1-1').split('-')
	const chapterNumber = parts[0]
	const lessonNumber = parts.slice(1).join('-')
	if (props.inlineSelect) {
		emit('select-lesson', {
			chapterNumber,
			lessonNumber,
			number: lesson.number,
		})
		return
	}
	if (props.editorLinks) {
		router.push({
			name: 'CourseDetail',
			params: { courseName: props.courseName },
			hash: '#course editor',
			query: { editLesson: lesson.number },
		})
	} else {
		router.push({
			name: 'Lesson',
			params: { courseName: props.courseName, chapterNumber, lessonNumber },
		})
	}
}

function addLesson() {
	emit('create-lesson', {
		chapter: props.chapter,
		lessonIdx: (props.chapter.lessons?.length ?? 0) + 1,
	})
}

function addUnit(lesson: OutlineLesson) {
	emit('create-unit', {
		chapter: props.chapter,
		parentLesson: lesson,
		lessonIdx: (lesson.units?.length ?? 0) + 1,
	})
}

function redirectToChapter() {
	if (!props.chapter.is_scorm_package) return
	;(event as Event | undefined)?.preventDefault()
	if (!user.data) {
		toast.success(__('Please enroll for this course to view this lesson'))
		return
	}
	router.push({
		name: 'SCORMChapter',
		params: {
			courseName: props.courseName,
			chapterName: props.chapter.name,
		},
	})
}
</script>
