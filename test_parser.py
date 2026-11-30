from code_parser import parse_python_code


sample_code = """
import os
import json
from pathlib import Path


class UserService:

    def get_user(self, user_id):
        return user_id

    def create_user(self, name, age=21):
        return name


def calculate_total(price, quantity):
    return price * quantity
"""


result = parse_python_code(sample_code)

print("\nCODE STRUCTURE ANALYSIS\n")

print("Classes:")
for item in result["classes"]:
    print(item)

print("\nFunctions:")
for item in result["functions"]:
    print(item)

print("\nImports:")
for item in result["imports"]:
    print(item)