<template>
	<section class="space-y-3">
		<div class="flex items-center justify-between">
			<h2 class="text-3xl-semibold text-ink-gray-9">
				{{ __('Your grade') }}
			</h2>
			<div v-if="grade.data" class="flex items-center gap-2">
				<Badge
					v-if="grade.data.is_pass != null"
					:theme="grade.data.is_pass ? 'green' : 'red'"
					size="lg"
				>
					{{ grade.data.is_pass ? __('Pass') : __('Fail') }}
				</Badge>
				<Badge theme="blue" size="lg">
					{{ grade.data.grade || __('No grade') }}
				</Badge>
			</div>
		</div>

		<div
			v-if="grade.loading && !grade.data"
			class="rounded-xl border border-outline-gray-2 bg-surface-gray-1 p-4 text-p-sm text-ink-gray-5"
		>
			{{ __('Loading your grade…') }}
		</div>

		<div
			v-else-if="grade.data?.percentage == null"
			class="rounded-xl border border-dashed border-outline-gray-3 bg-surface-gray-1 p-4 text-p-sm text-ink-gray-5"
		>
			{{ __('No grade yet — grades are computed once assignments are scored.') }}
		</div>

		<div
			v-else
			class="rounded-xl border border-outline-gray-2 bg-surface-base p-4"
		>
			<div class="mb-3 flex items-center gap-3">
				<div class="text-4xl font-bold text-ink-gray-9">
					{{ grade.data.percentage.toFixed(2) }}%
				</div>
				<div class="text-p-sm text-ink-gray-5">
					{{ __('Overall course percentage (droppables applied).') }}
				</div>
			</div>

			<div class="overflow-x-auto">
				<table class="w-full text-p-sm">
					<thead>
						<tr class="text-left text-ink-gray-5 border-b border-outline-gray-2">
							<th class="py-2 pr-3 font-medium">{{ __('Category') }}</th>
							<th class="py-2 pr-3 font-medium">{{ __('Average %') }}</th>
							<th class="py-2 pr-3 font-medium">{{ __('Weight') }}</th>
							<th class="py-2 pr-3 font-medium">{{ __('Kept') }}</th>
							<th class="py-2 font-medium">{{ __('Dropped') }}</th>
						</tr>
					</thead>
					<tbody>
						<tr
							v-for="cat in grade.data.categories"
							:key="cat.abbreviation || cat.title"
							class="border-b border-surface-gray-2"
						>
							<td class="py-2 pr-3 text-ink-gray-8">
								{{ cat.title }}
								<span v-if="cat.abbreviation" class="text-ink-gray-5">
									({{ cat.abbreviation }})
								</span>
							</td>
							<td class="py-2 pr-3 text-ink-gray-8">
								{{ cat.average != null ? cat.average.toFixed(2) : '0.00' }}
							</td>
							<td class="py-2 pr-3 text-ink-gray-8">{{ cat.weight }}%</td>
							<td class="py-2 pr-3 text-ink-gray-8">
								{{ cat.kept_count }} / {{ cat.eligible }}
							</td>
							<td class="py-2 text-ink-gray-8">{{ cat.dropped_count }}</td>
						</tr>
					</tbody>
				</table>
			</div>
		</div>
	</section>
</template>

<script setup>
import { Badge, createResource } from 'frappe-ui'

const props = defineProps({
	courseName: { type: String, required: true },
})

const grade = createResource({
	url: 'lms.lms.grading.get_member_grade',
	params: { course: props.courseName },
	auto: true,
})
</script>