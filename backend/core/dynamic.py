import dspy
import re
import keyword
from typing import Any, Dict, List, Type

class SchemaValidationError(Exception):
    """Raised when schema validation fails."""
    def __init__(self, message: str, errors: List[str] = None):
        super().__init__(message)
        self.errors = errors or []

class DynamicSignatureFactory:
    """Factory for creating DSPy signatures from JSON schemas."""
    
    SUPPORTED_TYPES = {"str", "int", "float", "bool"}
    
    @classmethod
    def create_signature(cls, name: str, schema: Dict[str, Any]) -> Type[dspy.Signature]:
        """
        Creates a new DSPy Signature class from the provided schema.
        
        Args:
            name: The name of the signature class.
            schema: A dictionary containing 'inputs' and 'outputs' definitions.
            
        Returns:
            A new class inheriting from dspy.Signature.
            
        Raises:
            SchemaValidationError: If the schema is invalid.
        """
        cls.validate_schema(schema)
        
        fields = {}
        annotations = {}
        
        type_map = {
            "str": str,
            "int": int,
            "float": float,
            "bool": bool
        }
        
        # Process inputs
        for inp in schema["inputs"]:
            field_name = inp["name"]
            desc = inp.get("desc", "")
            fields[field_name] = dspy.InputField(desc=desc)
            annotations[field_name] = type_map.get(inp.get("type"), str)
            
        # Process outputs
        for out in schema["outputs"]:
            field_name = out["name"]
            desc = out.get("desc", "")
            fields[field_name] = dspy.OutputField(desc=desc)
            annotations[field_name] = type_map.get(out.get("type"), str)
            
        fields['__annotations__'] = annotations
            
        # Create the class dynamically using the correct metaclass
        Sig = type(dspy.Signature)(name, (dspy.Signature,), fields.copy())
        
        # Restore fields as attributes because dspy.Signature metaclass removes them
        # (It moves them to model_fields, but tests/users expect to access them on the class)
        for field_name, field in fields.items():
            if field_name != '__annotations__':
                setattr(Sig, field_name, field)
                
        return Sig

    @classmethod
    def validate_schema(cls, schema: Dict[str, Any]) -> None:
        """
        Validates the schema structure and constraints.
        
        Raises:
            SchemaValidationError: If validation fails.
        """
        errors = []
        
        # Top level keys
        if "inputs" not in schema:
            errors.append("Schema must contain 'inputs' key.")
        if "outputs" not in schema:
            errors.append("Schema must contain 'outputs' key.")
            
        if errors:
            raise SchemaValidationError("\n".join(errors), errors=errors)
            
        inputs = schema.get("inputs", [])
        outputs = schema.get("outputs", [])
        
        # Count check
        if not isinstance(inputs, list) or len(inputs) == 0:
            errors.append("Schema must contain at least 1 input (inputs).") # Added plural hint
        if not isinstance(outputs, list) or len(outputs) == 0:
            errors.append("Schema must contain at least 1 output (outputs).") # Added plural hint
            
        if len(inputs) > 10:
            errors.append("Maximum 10 input fields allowed.")
        if len(outputs) > 10:
            errors.append("Maximum 10 output fields allowed.")
            
        seen_names = set()
        
        # Validate Fields
        def validate_field(field_list, field_type_label):
            for field in field_list:
                if not isinstance(field, dict):
                    errors.append(f"Invalid field format in {field_type_label}.")
                    continue
                    
                name = field.get("name")
                dtype = field.get("type")
                desc = field.get("desc")
                
                # Name validation
                if not name:
                    errors.append(f"Field in {field_type_label} missing 'name'.")
                else:
                    if not isinstance(name, str):
                        errors.append(f"Field name must be string: {name}")
                    elif len(name) > 50:
                        errors.append(f"Field name '{name}' exceeds 50 characters.")
                    elif name in seen_names:
                        errors.append(f"Duplicate field name found: '{name}'.")
                    elif keyword.iskeyword(name):
                        errors.append(f"Field name '{name}' is a reserved Python keyword.")
                    elif not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", name):
                        errors.append(f"Field name '{name}' must be a valid Python identifier.")
                    else:
                        seen_names.add(name)
                        
                # Type validation
                if not dtype:
                     # Handled by type check elsewhere or permissive if missing
                     pass
                else:
                    if dtype not in cls.SUPPORTED_TYPES:
                        errors.append(f"Invalid type '{dtype}' for field '{name}'. Supported: {cls.SUPPORTED_TYPES}")

                # Description validation
                if desc is not None:
                     if len(desc) > 200:
                         errors.append(f"Description for '{name}' exceeds 200 characters.")
                else:
                    # Based on tests, might be required or preserved. 
                    # Test 'raises_error_for_missing_field_desc' implies required.
                    errors.append(f"Field '{name}' missing description.")

        if "inputs" in schema:
            validate_field(inputs, "inputs")
        if "outputs" in schema:
            validate_field(outputs, "outputs")
            
        if errors:
            raise SchemaValidationError("; ".join(errors), errors=errors)
