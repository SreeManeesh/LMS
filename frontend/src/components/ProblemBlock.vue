<template>
	<div class="problem-block rounded-xl border border-outline-gray-2 bg-surface-base p-4 sm:p-5">
		<div v-if="problem.loading && !problem.data" class="text-p-sm text-ink-gray-5">
			{{ __('Loading problem…') }}
		</div>
		<div v-else-if="loadError" class="text-p-sm text-ink-gray-5">
			{{ loadError }}
		</div>
		<div v-else-if="detail" class="space-y-4">
			<div class="flex items-start justify-between gap-3">
				<div
					v-html="sanitizeRichHTML(detail.question)"
					class="min-w-0 text-p-base text-ink-gray-9 prose prose-sm max-w-none"
				/>
				<div class="flex shrink-0 items-center gap-2">
					<Badge v-if="statusLabel" :theme="statusTheme" size="sm">
						{{ statusLabel }}
					</Badge>
					<Badge theme="gray" size="sm">
						{{ marksText }}
					</Badge>
				</div>
			</div>

			<!-- Choices / Dropdown: single option -->
			<div v-if="isSingleChoice" class="space-y-2" data-testid="problem-options">
				<label
					v-for="opt in detail.options"
					:key="opt.field"
					class="flex items-start gap-2.5 cursor-pointer rounded-md border p-2.5 transition-colors"
					:class="
						answer === opt.text
							? 'border-[#123B75] bg-[#EEF4FB]'
							: 'border-outline-gray-2 hover:bg-surface-gray-2'
					"
				>
					<input
						type="radio"
						:name="`problem-${detail.name}`"
						:value="opt.text"
						v-model="answer"
						class="mt-0.5"
						:disabled="done"
					/>
					<span class="text-p-sm text-ink-gray-8">{{ opt.text }}</span>
				</label>
			</div>

			<!-- Multiple Select -->
			<div v-else-if="detail.type === 'Multiple Select'" class="space-y-2" data-testid="problem-options">
				<label
					v-for="opt in detail.options"
					:key="opt.field"
					class="flex items-start gap-2.5 cursor-pointer rounded-md border p-2.5 transition-colors"
					:class="
						multipleAnswer.includes(opt.text)
							? 'border-[#123B75] bg-[#EEF4FB]'
							: 'border-outline-gray-2 hover:bg-surface-gray-2'
					"
				>
					<input
						type="checkbox"
						:value="opt.text"
						v-model="multipleAnswer"
						class="mt-0.5"
						:disabled="done"
					/>
					<span class="text-p-sm text-ink-gray-8">{{ opt.text }}</span>
				</label>
				<p class="text-p-sm text-ink-gray-5">
					{{ __('Select all that apply.') }}
				</p>
			</div>

			<!-- User Input / Text Input / Adaptive / Math -->
			<div v-else-if="isTextType" class="space-y-2">
				<label class="block text-p-sm font-medium text-ink-gray-7">
					{{ detail.type === 'Math Expression Input' ? __('Expression') : __('Your answer') }}
				</label>
				<input
					v-model="answer"
					type="text"
					class="block w-full rounded-md border border-outline-gray-2 bg-surface-base px-3 py-2 text-p-sm text-ink-gray-8 focus:border-outline-gray-3 focus:outline-none"
					:placeholder="
						detail.type === 'Math Expression Input'
							? __('e.g. 50*2, sqrt(9), pi*2')
							: __('Type your answer here')
					"
					:disabled="done"
				/>
				<p v-if="detail.type === 'Math Expression Input'" class="text-p-sm text-ink-gray-5">
					{{ __('Accepted: numbers, + - * / ^ ( ) and functions sqrt/abs/floor/ceil/sin/cos/tan/log/ln/exp plus pi and e.') }}
				</p>
			</div>

			<!-- Numeric Input -->
			<div v-else-if="detail.type === 'Numeric Input'" class="space-y-2">
				<label class="block text-p-sm font-medium text-ink-gray-7">
					{{ __('Your answer') }}
				</label>
				<input
					v-model="answer"
					type="number"
					step="any"
					class="block w-full rounded-md border border-outline-gray-2 bg-surface-base px-3 py-2 text-p-sm text-ink-gray-8 focus:border-outline-gray-3 focus:outline-none"
					:disabled="done"
				/>
			</div>

			<!-- Drag and Drop -->
			<div v-else-if="detail.type === 'Drag and Drop'" class="space-y-3" data-testid="problem-dnd">
				<div
					class="flex flex-wrap gap-2 rounded-lg border border-outline-gray-2 bg-surface-gray-1 p-3 min-h-[2.5rem]"
				>
					<span v-if="!poolItems.length" class="text-p-sm text-ink-gray-5">
						{{ __('All items placed.') }}
					</span>
					<button
						v-for="item in poolItems"
						:key="item.id"
						type="button"
						class="rounded-md border border-outline-gray-2 bg-surface-base px-2.5 py-1 text-p-sm text-ink-gray-8 transition-colors"
						:class="activeGroup && !done ? 'cursor-pointer hover:bg-surface-gray-2' : 'opacity-60'"
						:disabled="done || !activeGroup"
						:title="activeGroup ? __('Place in {0}').format(activeGroup.title) : __('Click a group first')"
						@click="placeItem(item.id)"
					>
						{{ item.label }}
					</button>
				</div>
				<div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
					<div
						v-for="group in detail.groups"
						:key="group.id"
						class="rounded-lg border p-3 min-h-[4.5rem]"
						:class="
							activeGroup?.id === group.id
								? 'border-[#123B75] bg-[#EEF4FB]'
								: 'border-outline-gray-2 bg-surface-gray-1'
						"
						role="button"
						tabindex="0"
						@click="activeGroup = group"
						@keydown.enter="activeGroup = group"
					>
						<div class="mb-2 text-p-sm font-medium text-ink-gray-8">
							{{ group.title }}
						</div>
						<div v-if="assignedItems(group.id).length" class="flex flex-wrap gap-1.5">
							<span
								v-for="item in assignedItems(group.id)"
								:key="item.id"
								class="inline-flex items-center gap-1 rounded-md bg-surface-base border border-outline-gray-2 px-2 py-0.5 text-p-sm text-ink-gray-8"
							>
								{{ item.label }}
								<button
									v-if="!done"
									type="button"
									class="lucide-x size-3.5 text-ink-gray-5 hover:text-red-600"
									:aria-label="__('Remove')"
									@click.stop="unplaceItem(item.id)"
								/>
							</span>
						</div>
						<div v-else class="text-p-sm text-ink-gray-5">
							{{ __('Empty') }}
						</div>
					</div>
				</div>
				<p class="text-p-sm text-ink-gray-5">
					{{ __('Select a group, then click the items that belong to it.') }}
				</p>
			</div>

			<!-- Image Mapped Input -->
			<div v-else-if="detail.type === 'Image Mapped Input'" class="space-y-2" data-testid="problem-imagemap">
				<div class="relative inline-block max-w-full rounded-lg border border-outline-gray-2 overflow-hidden">
					<img
						:src="detail.image"
						:alt="__('Answer on the image')"
						class="block max-w-full"
						:style="{ maxHeight: '28rem' }"
						:class="done ? 'cursor-default' : 'cursor-crosshair'"
					/>
					<div
						v-for="region in detail.regions"
						:key="region.id"
						class="absolute border-2 transition-colors"
						:class="
							selectedRegion === region.id
								? 'border-[#123B75] bg-[#123B75]/20'
								: 'border-transparent hover:border-[#2563EB]/60 hover:bg-[#2563EB]/10'
						"
						:style="regionStyle(region)"
						@click="!done && (selectedRegion = region.id)"
					/>
				</div>
				<p class="text-p-sm text-ink-gray-5">
					{{ selectedRegion ? __('Selected a region.') : __('Click the region that answers the question.') }}
				</p>
			</div>

			<!-- Manual-graded types (Open Ended, Staff Graded Points, Custom …) -->
			<div v-else-if="isManualType" class="space-y-2" data-testid="problem-manual">
				<textarea
					v-model="answer"
					rows="4"
					class="block w-full resize-y rounded-md border border-outline-gray-2 bg-surface-base px-3 py-2 text-p-sm text-ink-gray-8 focus:border-outline-gray-3 focus:outline-none"
					:placeholder="__('Write your answer here')"
					:disabled="done"
				/>
				<p class="text-p-sm text-ink-gray-5">
					{{ __('This problem is graded by an instructor.') }}
				</p>
			</div>

			<!-- Result / status -->
			<div
				v-if="result"
				class="space-y-2 rounded-lg border p-3 text-p-sm"
				:class="
					result.correct
						? 'border-green-300 bg-green-50 text-green-800'
						: result.needs_manual_grading
							? 'border-blue-300 bg-blue-50 text-blue-800'
							: 'border-orange-300 bg-orange-50 text-orange-800'
				"
				data-testid="problem-result"
			>
				<div class="font-medium">
					<template v-if="result.needs_manual_grading">
						{{ __('Submitted — awaiting manual grading.') }}
					</template>
					<template v-else>
						{{ result.correct ? __('Correct!') : __('Not quite.') }}
						<span v-if="typeof result.score === 'number' && result.max_score">
							({{ result.score }} / {{ result.max_score }})
						</span>
					</template>
				</div>
				<div v-if="result.hint" class="rounded bg-white/60 p-2">
					<span class="font-medium">{{ __('Hint') }}:</span> {{ result.hint }}
				</div>
				<div v-if="result.feedback">{{ result.feedback }}</div>
			</div>

			<div v-if="attemptsUsed" class="text-p-sm text-ink-gray-5">
				{{ __('Attempts used: {0}').format(attemptsUsed) }}
				<span v-if="detail.max_attempts">
					· {{ __('{0} left').format(Math.max(detail.max_attempts - attemptsUsed, 0)) }}
				</span>
			</div>

			<div class="flex items-center gap-3 pt-1">
				<Button
					variant="solid"
					:loading="submitting"
					:disabled="done || !readyToSubmit"
					@click="submitAnswer"
				>
					{{ __('Submit answer') }}
				</Button>
				<span v-if="done && !result?.needs_manual_grading" class="text-p-sm text-ink-gray-5">
					{{ detail.max_attempts && !result?.correct ? __('No attempts remaining.') : __('Answered.') }}
				</span>
			</div>
		</div>
	</div>
</template>

<script setup>
import { Badge, Button, call, createResource } from 'frappe-ui'
import { computed, reactive, ref } from 'vue'
import { sanitizeRichHTML } from '@/utils/sanitizeRichHTML'

const props = defineProps({
	course: { type: String, required: true },
	lesson: { type: String, required: true },
	question: { type: String, required: true },
})

const SINGLE_CHOICE_TYPES = ['Choices', 'Dropdown']
const TEXT_TYPES = [
	'User Input',
	'Text Input',
	'Adaptive Hint Problem',
	'Math Expression Input',
]
const MANUAL_TYPES = [
	'Open Ended',
	'Staff Graded Points',
	'Blank Common Problem',
	'Custom JavaScript',
	'Custom Python',
	'Circuit Schematic Builder',
]

const detail = ref(null)
const loadError = ref('')
const answer = ref('')
const multipleAnswer = ref([])
const selectedRegion = ref('')
const activeGroup = ref(null)
const mapping = reactive({})
const result = ref(null)
const submitting = ref(false)
const attemptsUsed = ref(0)

const problem = createResource({
	url: 'lms.lms.grading.get_problem',
	params: {
		course: props.course,
		lesson: props.lesson,
		question: props.question,
	},
	onSuccess(data) {
		loadError.value = ''
		detail.value = data
		state.fetch()
	},
	onError(err) {
		loadError.value =
			(err?.messages && err.messages[0]) ||
			err?.message ||
			__('Could not load this problem.')
	},
})

// Restore prior attempts so a refresh keeps showing the student's state.
const state = createResource({
	url: 'lms.lms.grading.get_problem_state',
	params: {
		course: props.course,
		lesson: props.lesson,
		question: props.question,
	},
	onSuccess(data) {
		if (!data) return
		attemptsUsed.value = data.attempts || 0
		if (data.is_correct || data.status === 'Graded') {
			result.value = {
				correct: Boolean(data.is_correct),
				needs_manual_grading: false,
				score: data.score,
				max_score: data.max_score,
				feedback: data.feedback,
				hint: null,
			}
		} else if (data.status === 'Needs Manual Grading') {
			result.value = {
				correct: false,
				needs_manual_grading: true,
			}
		} else if (
			detail.value?.max_attempts &&
			data.attempts >= detail.value.max_attempts &&
			!data.is_correct
		) {
			// Wrong answer with the attempt budget exhausted: the problem is
			// done. Lock the answer surface and surface the outcome so a
			// refresh keeps showing "No attempts remaining." instead of an
			// editable-but-dead form.
			result.value = {
				correct: false,
				needs_manual_grading: false,
				score: data.score,
				max_score: data.max_score,
				feedback: data.feedback,
				hint: null,
			}
		}
	},
})

const isSingleChoice = computed(() =>
	SINGLE_CHOICE_TYPES.includes(detail.value?.type)
)
const isTextType = computed(() => TEXT_TYPES.includes(detail.value?.type))
const isManualType = computed(() => MANUAL_TYPES.includes(detail.value?.type))

const marksText = computed(() =>
	detail.value?.marks
		? __('{0} pts').format(detail.value.marks)
		: __('1 pt')
)

const poolItems = computed(() =>
	(detail.value?.items || []).filter(
		(item) => !Object.prototype.hasOwnProperty.call(mapping, item.id)
	)
)

const assignedItems = (groupId) =>
	(detail.value?.items || []).filter((item) => mapping[item.id] === groupId)

const placeItem = (itemId) => {
	if (!activeGroup.value) return
	mapping[itemId] = activeGroup.value.id
}

const unplaceItem = (itemId) => {
	delete mapping[itemId]
}

const regionStyle = (region) => ({
	left: `${region.x}%`,
	top: `${region.y}%`,
	width: `${region.w}%`,
	height: `${region.h}%`,
})

const done = computed(() =>
	Boolean(
		result.value &&
			(result.value.correct ||
				result.value.needs_manual_grading ||
				(detail.value.max_attempts &&
					attemptsUsed.value >= detail.value.max_attempts))
	)
)

const readyToSubmit = computed(() => {
	const type = detail.value?.type
	if (!type) return false
	if (type === 'Multiple Select') return multipleAnswer.value.length > 0
	if (type === 'Drag and Drop') return Object.keys(mapping).length > 0
	if (type === 'Image Mapped Input') return Boolean(selectedRegion.value)
	return String(answer.value ?? '').trim().length > 0
})

const statusLabel = computed(() => {
	if (!result.value) return ''
	if (result.value.needs_manual_grading) return __('Needs grading')
	if (result.value.correct) return __('Solved')
	return __('Attempted')
})

const statusTheme = computed(() => {
	if (!result.value) return 'gray'
	if (result.value.needs_manual_grading) return 'blue'
	if (result.value.correct) return 'green'
	return 'orange'
})

const buildAnswer = () => {
	const type = detail.value.type
	switch (type) {
		case 'Multiple Select':
			return JSON.stringify(multipleAnswer.value)
		case 'Drag and Drop':
			return JSON.stringify({ ...mapping })
		case 'Image Mapped Input':
			return JSON.stringify({ region: selectedRegion.value })
		case 'Numeric Input':
			return answer.value
		default: {
			// JSON-encode strings so the server reliably sees quoted text.
			const raw = String(answer.value ?? '')
			try {
				// Already valid JSON (e.g. a pasted string)? Keep as is.
				JSON.parse(raw)
				return raw
			} catch {
				return JSON.stringify(raw)
			}
		}
	}
}

const submitAnswer = () => {
	if (submitting.value || !readyToSubmit.value) return
	submitting.value = true
	call('lms.lms.grading.submit_problem', {
		course: props.course,
		lesson: props.lesson,
		question: props.question,
		answer: buildAnswer(),
		question_type: detail.value.type,
	})
		.then((data) => {
			result.value = data
			attemptsUsed.value = data.attempts_used || 0
		})
		.catch((err) => {
			const msg =
				(err?.messages && err.messages[0]) ||
				err?.message ||
				__('Could not submit your answer.')
			result.value = {
				correct: false,
				needs_manual_grading: false,
				feedback: msg,
				hint: null,
				score: null,
				max_score: null,
			}
		})
		.finally(() => {
			submitting.value = false
		})
}
</script>