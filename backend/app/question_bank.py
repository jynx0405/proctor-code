"""Curated coding question bank with multi-language starter templates."""

import secrets
from typing import Any

QUESTION_BANK: list[dict[str, Any]] = [
    {
        "id": "two-sum",
        "title": "Two Sum",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an array of integers, return the indices of the two numbers that "
            "add up to a given target. Assume exactly one solution exists."
        ),
        "description": [
            "You are given an integer array nums and an integer target.",
            (
                "Return the indices of the two distinct elements in nums whose sum "
                "equals target. You may not use the same element twice, and you can "
                "return the answer in any order."
            ),
        ],
        "examples": [
            {
                "input": "nums = [2, 7, 11, 15], target = 9",
                "output": "[0, 1]",
                "explanation": "nums[0] + nums[1] == 2 + 7 == 9, so return [0, 1].",
            },
            {
                "input": "nums = [3, 2, 4], target = 6",
                "output": "[1, 2]",
                "explanation": "nums[1] + nums[2] == 2 + 4 == 6.",
            },
            {
                "input": "nums = [3, 3], target = 6",
                "output": "[0, 1]",
                "explanation": None,
            },
        ],
        "constraints": [
            "2 <= nums.length <= 10^4",
            "-10^9 <= nums[i] <= 10^9",
            "-10^9 <= target <= 10^9",
            "Exactly one valid solution exists.",
        ],
        "starter_templates": {
            "python": (
                "def two_sum(nums: list[int], target: int) -> list[int]:\n"
                '    """Return indices of the two numbers adding up to target."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    vector<int> twoSum(vector<int>& nums, int target) {\n"
                "        // Write your solution here\n"
                "        return {};\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} nums\n"
                " * @param {number} target\n"
                " * @return {number[]}\n"
                " */\n"
                "function twoSum(nums, target) {\n"
                "  // Write your solution here\n"
                "  return [];\n"
                "}\n"
            ),
        },
    },
    {
        "id": "valid-parentheses",
        "title": "Valid Parentheses",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given a string s containing just the characters '(', ')', '{', '}', "
            "'[' and ']', determine if the input string is valid."
        ),
        "description": [
            "An input string is valid if open brackets are closed by the same type of brackets.",
            "Open brackets must be closed in the correct order, and every close bracket has a corresponding open bracket of the same type.",
        ],
        "examples": [
            {
                "input": 's = "()"',
                "output": "true",
                "explanation": None,
            },
            {
                "input": 's = "()[]{}"',
                "output": "true",
                "explanation": None,
            },
            {
                "input": 's = "(]"',
                "output": "false",
                "explanation": "The opening '(' does not match the closing ']'.",
            },
        ],
        "constraints": [
            "1 <= s.length <= 10^4",
            "s consists of parentheses only '()[]{}'.",
        ],
        "starter_templates": {
            "python": (
                "def is_valid(s: str) -> bool:\n"
                '    """Return True if brackets in s are balanced and properly nested."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <string>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    bool isValid(string s) {\n"
                "        // Write your solution here\n"
                "        return false;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {string} s\n"
                " * @return {boolean}\n"
                " */\n"
                "function isValid(s) {\n"
                "  // Write your solution here\n"
                "  return false;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "best-time-to-buy-and-sell-stock",
        "title": "Best Time to Buy and Sell Stock",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an array prices where prices[i] is the price of a given stock on "
            "the ith day, return the maximum profit you can achieve from one transaction."
        ),
        "description": [
            "You want to maximize your profit by choosing a single day to buy one stock and choosing a different day in the future to sell that stock.",
            "Return the maximum profit you can achieve from this transaction. If you cannot achieve any profit, return 0.",
        ],
        "examples": [
            {
                "input": "prices = [7, 1, 5, 3, 6, 4]",
                "output": "5",
                "explanation": "Buy on day 2 (price = 1) and sell on day 5 (price = 6), profit = 6 - 1 = 5.",
            },
            {
                "input": "prices = [7, 6, 4, 3, 1]",
                "output": "0",
                "explanation": "No profitable transaction is possible, so return 0.",
            },
        ],
        "constraints": [
            "1 <= prices.length <= 10^5",
            "0 <= prices[i] <= 10^4",
        ],
        "starter_templates": {
            "python": (
                "def max_profit(prices: list[int]) -> int:\n"
                '    """Return the maximum single-transaction profit."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    int maxProfit(vector<int>& prices) {\n"
                "        // Write your solution here\n"
                "        return 0;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} prices\n"
                " * @return {number}\n"
                " */\n"
                "function maxProfit(prices) {\n"
                "  // Write your solution here\n"
                "  return 0;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "maximum-subarray",
        "title": "Maximum Subarray",
        "difficulty": "Medium",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an integer array nums, find the contiguous subarray with the "
            "largest sum and return its sum."
        ),
        "description": [
            "A subarray is a contiguous non-empty part of an array.",
            "Compute the maximum possible sum over all contiguous subarrays of nums.",
        ],
        "examples": [
            {
                "input": "nums = [-2, 1, -3, 4, -1, 2, 1, -5, 4]",
                "output": "6",
                "explanation": "The subarray [4, -1, 2, 1] has the largest sum 6.",
            },
            {
                "input": "nums = [1]",
                "output": "1",
                "explanation": None,
            },
            {
                "input": "nums = [5, 4, -1, 7, 8]",
                "output": "23",
                "explanation": "The subarray [5, 4, -1, 7, 8] has sum 23.",
            },
        ],
        "constraints": [
            "1 <= nums.length <= 10^5",
            "-10^4 <= nums[i] <= 10^4",
        ],
        "starter_templates": {
            "python": (
                "def max_subarray(nums: list[int]) -> int:\n"
                '    """Return the largest sum of any contiguous subarray."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    int maxSubArray(vector<int>& nums) {\n"
                "        // Write your solution here\n"
                "        return 0;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} nums\n"
                " * @return {number}\n"
                " */\n"
                "function maxSubArray(nums) {\n"
                "  // Write your solution here\n"
                "  return 0;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "contains-duplicate",
        "title": "Contains Duplicate",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an integer array nums, return true if any value appears at least "
            "twice in the array, and return false if every element is distinct."
        ),
        "description": [
            "Inspect all integers in nums and determine whether any duplicate exists.",
            "Aim for linear O(n) average time complexity.",
        ],
        "examples": [
            {
                "input": "nums = [1, 2, 3, 1]",
                "output": "true",
                "explanation": "1 appears at indices 0 and 3.",
            },
            {
                "input": "nums = [1, 2, 3, 4]",
                "output": "false",
                "explanation": "All elements are distinct.",
            },
        ],
        "constraints": [
            "1 <= nums.length <= 10^5",
            "-10^9 <= nums[i] <= 10^9",
        ],
        "starter_templates": {
            "python": (
                "def contains_duplicate(nums: list[int]) -> bool:\n"
                '    """Return True if any integer appears at least twice."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    bool containsDuplicate(vector<int>& nums) {\n"
                "        // Write your solution here\n"
                "        return false;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} nums\n"
                " * @return {boolean}\n"
                " */\n"
                "function containsDuplicate(nums) {\n"
                "  // Write your solution here\n"
                "  return false;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "valid-anagram",
        "title": "Valid Anagram",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given two strings s and t, return true if t is an anagram of s, "
            "and false otherwise."
        ),
        "description": [
            "An anagram is a word or phrase formed by rearranging the letters of a different word or phrase, using all original letters exactly once.",
            "Determine whether s and t contain the exact same character frequencies.",
        ],
        "examples": [
            {
                "input": 's = "anagram", t = "nagaram"',
                "output": "true",
                "explanation": None,
            },
            {
                "input": 's = "rat", t = "car"',
                "output": "false",
                "explanation": "The character frequencies do not match.",
            },
        ],
        "constraints": [
            "1 <= s.length, t.length <= 5 * 10^4",
            "s and t consist of lowercase English letters.",
        ],
        "starter_templates": {
            "python": (
                "def is_anagram(s: str, t: str) -> bool:\n"
                '    """Return True if t is an anagram of s."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <string>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    bool isAnagram(string s, string t) {\n"
                "        // Write your solution here\n"
                "        return false;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {string} s\n"
                " * @param {string} t\n"
                " * @return {boolean}\n"
                " */\n"
                "function isAnagram(s, t) {\n"
                "  // Write your solution here\n"
                "  return false;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "valid-palindrome",
        "title": "Valid Palindrome",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given a string s, return true if it is a palindrome after converting "
            "all uppercase letters into lowercase and removing all non-alphanumeric characters."
        ),
        "description": [
            "Alphanumeric characters include letters and numbers.",
            "Check whether the filtered string reads the same forward and backward.",
        ],
        "examples": [
            {
                "input": 's = "A man, a plan, a canal: Panama"',
                "output": "true",
                "explanation": '"amanaplanacanalpanama" is a palindrome.',
            },
            {
                "input": 's = "race a car"',
                "output": "false",
                "explanation": '"raceacar" is not a palindrome.',
            },
        ],
        "constraints": [
            "1 <= s.length <= 2 * 10^5",
            "s consists only of printable ASCII characters.",
        ],
        "starter_templates": {
            "python": (
                "def is_palindrome(s: str) -> bool:\n"
                '    """Return True if s is an alphanumeric palindrome."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <string>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    bool isPalindrome(string s) {\n"
                "        // Write your solution here\n"
                "        return false;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {string} s\n"
                " * @return {boolean}\n"
                " */\n"
                "function isPalindrome(s) {\n"
                "  // Write your solution here\n"
                "  return false;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "binary-search",
        "title": "Binary Search",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given a sorted array of distinct integers nums and a target value, "
            "return the index of target if it exists, or -1 otherwise."
        ),
        "description": [
            "You are given an integer array nums sorted in ascending order and an integer target.",
            "Implement an algorithm with O(log n) runtime complexity.",
        ],
        "examples": [
            {
                "input": "nums = [-1, 0, 3, 5, 9, 12], target = 9",
                "output": "4",
                "explanation": "9 exists in nums and its index is 4.",
            },
            {
                "input": "nums = [-1, 0, 3, 5, 9, 12], target = 2",
                "output": "-1",
                "explanation": "2 does not exist in nums so return -1.",
            },
        ],
        "constraints": [
            "1 <= nums.length <= 10^4",
            "-10^4 < nums[i], target < 10^4",
            "All integers in nums are unique and sorted in ascending order.",
        ],
        "starter_templates": {
            "python": (
                "def search(nums: list[int], target: int) -> int:\n"
                '    """Return index of target in sorted nums, or -1."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    int search(vector<int>& nums, int target) {\n"
                "        // Write your solution here\n"
                "        return -1;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} nums\n"
                " * @param {number} target\n"
                " * @return {number}\n"
                " */\n"
                "function search(nums, target) {\n"
                "  // Write your solution here\n"
                "  return -1;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "move-zeroes",
        "title": "Move Zeroes",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an integer array nums, move all 0s to the end of it while "
            "maintaining the relative order of the non-zero elements."
        ),
        "description": [
            "Modify the array in-place without making a copy of the array.",
            "Preserve the relative order of all non-zero elements.",
        ],
        "examples": [
            {
                "input": "nums = [0, 1, 0, 3, 12]",
                "output": "[1, 3, 12, 0, 0]",
                "explanation": None,
            },
            {
                "input": "nums = [0]",
                "output": "[0]",
                "explanation": None,
            },
        ],
        "constraints": [
            "1 <= nums.length <= 10^4",
            "-2^31 <= nums[i] <= 2^31 - 1",
        ],
        "starter_templates": {
            "python": (
                "def move_zeroes(nums: list[int]) -> None:\n"
                '    """Move all zeroes to the end of nums in-place."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    void moveZeroes(vector<int>& nums) {\n"
                "        // Write your solution here\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} nums\n"
                " * @return {void} Do not return anything, modify nums in-place.\n"
                " */\n"
                "function moveZeroes(nums) {\n"
                "  // Write your solution here\n"
                "}\n"
            ),
        },
    },
    {
        "id": "climbing-stairs",
        "title": "Climbing Stairs",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "You are climbing a staircase that takes n steps to reach the top. "
            "Each time you can either climb 1 or 2 steps. Return how many distinct ways you can climb to the top."
        ),
        "description": [
            "At each step you may advance by 1 or 2 stairs.",
            "Compute the total number of distinct step sequences that sum to n.",
        ],
        "examples": [
            {
                "input": "n = 2",
                "output": "2",
                "explanation": "1+1 and 2.",
            },
            {
                "input": "n = 3",
                "output": "3",
                "explanation": "1+1+1, 1+2, and 2+1.",
            },
        ],
        "constraints": [
            "1 <= n <= 45",
        ],
        "starter_templates": {
            "python": (
                "def climb_stairs(n: int) -> int:\n"
                '    """Return number of distinct ways to climb n stairs."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "class Solution {\n"
                "public:\n"
                "    int climbStairs(int n) {\n"
                "        // Write your solution here\n"
                "        return 0;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number} n\n"
                " * @return {number}\n"
                " */\n"
                "function climbStairs(n) {\n"
                "  // Write your solution here\n"
                "  return 0;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "missing-number",
        "title": "Missing Number",
        "difficulty": "Easy",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an array nums containing n distinct numbers in the range [0, n], "
            "return the only number in the range that is missing from the array."
        ),
        "description": [
            "Every integer from 0 to n appears at most once in nums, with exactly one missing.",
            "Aim for O(n) time and O(1) extra space.",
        ],
        "examples": [
            {
                "input": "nums = [3, 0, 1]",
                "output": "2",
                "explanation": "n = 3, so numbers are in [0, 3]. 2 is missing.",
            },
            {
                "input": "nums = [0, 1]",
                "output": "2",
                "explanation": "n = 2, so 2 is missing.",
            },
        ],
        "constraints": [
            "n == nums.length",
            "1 <= n <= 10^4",
            "0 <= nums[i] <= n",
            "All numbers in nums are unique.",
        ],
        "starter_templates": {
            "python": (
                "def missing_number(nums: list[int]) -> int:\n"
                '    """Return the missing integer in range [0, n]."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    int missingNumber(vector<int>& nums) {\n"
                "        // Write your solution here\n"
                "        return 0;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} nums\n"
                " * @return {number}\n"
                " */\n"
                "function missingNumber(nums) {\n"
                "  // Write your solution here\n"
                "  return 0;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "longest-substring-without-repeating",
        "title": "Longest Substring Without Repeating Characters",
        "difficulty": "Medium",
        "time_limit_minutes": 15,
        "prompt": (
            "Given a string s, find the length of the longest substring without "
            "duplicate characters."
        ),
        "description": [
            "A substring is a contiguous sequence of characters within a string.",
            "Return the maximum length of a substring in s where all characters are distinct.",
        ],
        "examples": [
            {
                "input": 's = "abcabcbb"',
                "output": "3",
                "explanation": 'The answer is "abc", with the length of 3.',
            },
            {
                "input": 's = "bbbbb"',
                "output": "1",
                "explanation": 'The answer is "b", with the length of 1.',
            },
            {
                "input": 's = "pwwkew"',
                "output": "3",
                "explanation": 'The answer is "wke", with the length of 3.',
            },
        ],
        "constraints": [
            "0 <= s.length <= 5 * 10^4",
            "s consists of English letters, digits, symbols, and spaces.",
        ],
        "starter_templates": {
            "python": (
                "def length_of_longest_substring(s: str) -> int:\n"
                '    """Return length of the longest substring without repeating characters."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <string>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    int lengthOfLongestSubstring(string s) {\n"
                "        // Write your solution here\n"
                "        return 0;\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {string} s\n"
                " * @return {number}\n"
                " */\n"
                "function lengthOfLongestSubstring(s) {\n"
                "  // Write your solution here\n"
                "  return 0;\n"
                "}\n"
            ),
        },
    },
    {
        "id": "product-of-array-except-self",
        "title": "Product of Array Except Self",
        "difficulty": "Medium",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an integer array nums, return an array answer such that answer[i] "
            "is equal to the product of all the elements of nums except nums[i]."
        ),
        "description": [
            "Solve the problem in O(n) time without using the division operation.",
            "The product of any prefix or suffix of nums is guaranteed to fit in a 32-bit integer.",
        ],
        "examples": [
            {
                "input": "nums = [1, 2, 3, 4]",
                "output": "[24, 12, 8, 6]",
                "explanation": None,
            },
            {
                "input": "nums = [-1, 1, 0, -3, 3]",
                "output": "[0, 0, 9, 0, 0]",
                "explanation": None,
            },
        ],
        "constraints": [
            "2 <= nums.length <= 10^5",
            "-30 <= nums[i] <= 30",
        ],
        "starter_templates": {
            "python": (
                "def product_except_self(nums: list[int]) -> list[int]:\n"
                '    """Return array where each element is the product of all others."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    vector<int> productExceptSelf(vector<int>& nums) {\n"
                "        // Write your solution here\n"
                "        return {};\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[]} nums\n"
                " * @return {number[]}\n"
                " */\n"
                "function productExceptSelf(nums) {\n"
                "  // Write your solution here\n"
                "  return [];\n"
                "}\n"
            ),
        },
    },
    {
        "id": "group-anagrams",
        "title": "Group Anagrams",
        "difficulty": "Medium",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an array of strings strs, group the anagrams together. "
            "You can return the answer in any order."
        ),
        "description": [
            "Two strings belong to the same group if one can be formed by rearranging the letters of the other.",
            "Return a list of groups containing all input strings.",
        ],
        "examples": [
            {
                "input": 'strs = ["eat", "tea", "tan", "ate", "nat", "bat"]',
                "output": '[["bat"], ["nat", "tan"], ["ate", "eat", "tea"]]',
                "explanation": None,
            },
            {
                "input": 'strs = [""]',
                "output": '[[""]]',
                "explanation": None,
            },
        ],
        "constraints": [
            "1 <= strs.length <= 10^4",
            "0 <= strs[i].length <= 100",
            "strs[i] consists of lowercase English letters.",
        ],
        "starter_templates": {
            "python": (
                "def group_anagrams(strs: list[str]) -> list[list[str]]:\n"
                '    """Group strings that are anagrams of each other."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <string>\n"
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    vector<vector<string>> groupAnagrams(vector<string>& strs) {\n"
                "        // Write your solution here\n"
                "        return {};\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {string[]} strs\n"
                " * @return {string[][]}\n"
                " */\n"
                "function groupAnagrams(strs) {\n"
                "  // Write your solution here\n"
                "  return [];\n"
                "}\n"
            ),
        },
    },
    {
        "id": "merge-intervals",
        "title": "Merge Intervals",
        "difficulty": "Medium",
        "time_limit_minutes": 15,
        "prompt": (
            "Given an array of intervals where intervals[i] = [start_i, end_i], "
            "merge all overlapping intervals and return an array of the non-overlapping intervals."
        ),
        "description": [
            "Two intervals [a, b] and [c, d] overlap if c <= b (assuming a <= c).",
            "Return the merged intervals covering all ranges in the input.",
        ],
        "examples": [
            {
                "input": "intervals = [[1, 3], [2, 6], [8, 10], [15, 18]]",
                "output": "[[1, 6], [8, 10], [15, 18]]",
                "explanation": "Intervals [1, 3] and [2, 6] overlap and merge into [1, 6].",
            },
            {
                "input": "intervals = [[1, 4], [4, 5]]",
                "output": "[[1, 5]]",
                "explanation": "Touching endpoints [1, 4] and [4, 5] are considered overlapping.",
            },
        ],
        "constraints": [
            "1 <= intervals.length <= 10^4",
            "intervals[i].length == 2",
            "0 <= start_i <= end_i <= 10^4",
        ],
        "starter_templates": {
            "python": (
                "def merge(intervals: list[list[int]]) -> list[list[int]]:\n"
                '    """Merge all overlapping intervals."""\n'
                "    # Write your solution here\n"
                "    pass\n"
            ),
            "cpp": (
                "#include <vector>\n"
                "using namespace std;\n\n"
                "class Solution {\n"
                "public:\n"
                "    vector<vector<int>> merge(vector<vector<int>>& intervals) {\n"
                "        // Write your solution here\n"
                "        return {};\n"
                "    }\n"
                "};\n"
            ),
            "javascript": (
                "/**\n"
                " * @param {number[][]} intervals\n"
                " * @return {number[][]}\n"
                " */\n"
                "function merge(intervals) {\n"
                "  // Write your solution here\n"
                "  return [];\n"
                "}\n"
            ),
        },
    },
]

QUESTIONS_BY_ID: dict[str, dict[str, Any]] = {q["id"]: q for q in QUESTION_BANK}


def pick_random_question() -> dict[str, Any]:
    """Randomly select a coding question from the question bank."""
    return secrets.choice(QUESTION_BANK)


def get_question_by_id(question_id: str | None) -> dict[str, Any]:
    """Return a question by ID, falling back to the default question if missing."""
    if question_id and question_id in QUESTIONS_BY_ID:
        return QUESTIONS_BY_ID[question_id]
    return QUESTION_BANK[0]
