"""Example 1: Given a string s, return true if it is a palindrome, false otherwise.

A string is a palindrome if it reads the same forward as backward. That means, after reversing it, it is still the same string.
For example: “abcdcba”, or “racecar”."""


def isPalindrome(string):
    left = 0
    right = len(string) - 1
    while left < right:
        if string[left] != string[right]:
            return False
        left += 1
        right -= 1

    return True


print(isPalindrome("1abcdcba1"))
"""Example 2: Given a sorted array of unique integers and a target integer, return true if there exists a pair of numbers that sum to target, false otherwise. This problem is similar to Two Sum. (In Two Sum, the input is not sorted).

For example, given nums = [1, 2, 4, 6, 8, 9, 14, 15] and target = 13, return true because 4 + 9 = 13.
"""


def TwoSUmProblems(nums, target):
    left = 0
    right = len(nums) - 1
    while left < right:
        if nums[left] + nums[right] == target:
            return True
        elif nums[left] + nums[right] < target:
            left += 1
        else:
            right -= 1
    return False


""" Given two sorted integer arrays arr1 and arr2, return a new array that combines both of them and is also sorted.

"""


def twoArraySum(arr1, arr2):
    i = 0
    j = 0

    combined_array = []
    while i < len(arr1) and j < len(arr2):
        if arr1[i] < arr2[j]:
            combined_array.append(arr1[i])
            i += 1
        else:
            combined_array.append(arr2[j])
            j += 1
    while i < len(arr1):
        combined_array.append(arr1[i])
        i += 1
    while j < len(arr2):
        combined_array.append(arr2[j])
        j += 1
    return combined_array


print(twoArraySum([31, 33, 42], [0, 22, 32, 40, 44]))
