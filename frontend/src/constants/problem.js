export const CODING_PROBLEM = {
  id: 'two-sum',
  title: 'Two Sum',
  difficulty: 'Easy',
  timeLimitMinutes: 15,
  prompt:
    'Given an array of integers, return the indices of the two numbers that add up to a given target. Assume exactly one solution exists.',
  description: [
    'You are given an integer array nums and an integer target.',
    'Return the indices of the two distinct elements in nums whose sum equals target. You may not use the same element twice, and you can return the answer in any order.',
  ],
  examples: [
    {
      input: 'nums = [2, 7, 11, 15], target = 9',
      output: '[0, 1]',
      explanation: 'nums[0] + nums[1] == 2 + 7 == 9, so return [0, 1].',
    },
    {
      input: 'nums = [3, 2, 4], target = 6',
      output: '[1, 2]',
      explanation: 'nums[1] + nums[2] == 2 + 4 == 6.',
    },
    {
      input: 'nums = [3, 3], target = 6',
      output: '[0, 1]',
      explanation: null,
    },
  ],
  constraints: [
    '2 <= nums.length <= 10^4',
    '-10^9 <= nums[i] <= 10^9',
    '-10^9 <= target <= 10^9',
    'Exactly one valid solution exists.',
  ],
};

export const LANGUAGE_OPTIONS = [
  { value: 'python', label: 'Python', monacoLang: 'python' },
  { value: 'cpp', label: 'C++', monacoLang: 'cpp' },
  { value: 'javascript', label: 'JavaScript', monacoLang: 'javascript' },
];

export const STARTER_TEMPLATES = {
  python: `def two_sum(nums: list[int], target: int) -> list[int]:
    """Return indices of the two numbers adding up to target."""
    # Write your solution here
    pass
`,
  cpp: `#include <vector>
using namespace std;

class Solution {
public:
    vector<int> twoSum(vector<int>& nums, int target) {
        // Write your solution here
        return {};
    }
};
`,
  javascript: `/**
 * @param {number[]} nums
 * @param {number} target
 * @return {number[]}
 */
function twoSum(nums, target) {
  // Write your solution here
  return [];
}
`,
};
