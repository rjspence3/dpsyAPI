import pytest
import dspy
from backend.core.dynamic import DynamicSignatureFactory, SchemaValidationError

class TestDynamicSignatureFactory:
    """Tests for DynamicSignatureFactory.create_signature()"""
    
    # Happy Path Tests
    def test_creates_signature_with_single_input_output(self):
        """Should create valid DSPy Signature from minimal schema."""
        schema = {
            "inputs": [{"name": "text", "type": "str", "desc": "Input text"}],
            "outputs": [{"name": "result", "type": "str", "desc": "Output result"}]
        }
        
        Sig = DynamicSignatureFactory.create_signature("TestSig", schema)
        
        assert issubclass(Sig, dspy.Signature)
        assert hasattr(Sig, 'text')
        assert hasattr(Sig, 'result')
        assert Sig.model_fields['text'].json_schema_extra['__dspy_field_type'] == 'input'
        assert Sig.model_fields['result'].json_schema_extra['__dspy_field_type'] == 'output'
    
    def test_creates_signature_with_multiple_inputs_outputs(self):
        """Should handle multiple input and output fields."""
        schema = {
            "inputs": [
                {"name": "email_body", "type": "str", "desc": "Email content"},
                {"name": "sender", "type": "str", "desc": "Sender address"},
                {"name": "priority", "type": "int", "desc": "Priority level"}
            ],
            "outputs": [
                {"name": "category", "type": "str", "desc": "Email category"},
                {"name": "urgency", "type": "bool", "desc": "Is urgent"}
            ]
        }
        
        Sig = DynamicSignatureFactory.create_signature("EmailClassifier", schema)
        
        # Verify all inputs
        assert hasattr(Sig, 'email_body')
        assert hasattr(Sig, 'sender')
        assert hasattr(Sig, 'priority')
        # Verify all outputs
        assert hasattr(Sig, 'category')
        assert hasattr(Sig, 'urgency')
    
    def test_preserves_field_descriptions(self):
        """Field descriptions should be preserved in DSPy fields."""
        schema = {
            "inputs": [{"name": "query", "type": "str", "desc": "User search query"}],
            "outputs": [{"name": "answer", "type": "str", "desc": "Generated answer"}]
        }
        
        Sig = DynamicSignatureFactory.create_signature("QA", schema)
        
        assert Sig.model_fields['query'].json_schema_extra['desc'] == "User search query"
        assert Sig.model_fields['answer'].json_schema_extra['desc'] == "Generated answer"
    
    def test_signature_name_matches_parameter(self):
        """Created class should have the specified name."""
        schema = {
            "inputs": [{"name": "x", "type": "str", "desc": "Input"}],
            "outputs": [{"name": "y", "type": "str", "desc": "Output"}]
        }
        
        Sig = DynamicSignatureFactory.create_signature("MyCustomSignature", schema)
        
        assert Sig.__name__ == "MyCustomSignature"
    
    # Validation Error Tests
    def test_raises_error_for_empty_inputs(self):
        """Should reject schema with no inputs."""
        schema = {
            "inputs": [],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "inputs" in str(exc_info.value).lower()
        assert "at least 1" in str(exc_info.value).lower()
    
    def test_raises_error_for_empty_outputs(self):
        """Should reject schema with no outputs."""
        schema = {
            "inputs": [{"name": "x", "type": "str", "desc": "Input"}],
            "outputs": []
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "outputs" in str(exc_info.value).lower()
    
    def test_raises_error_for_missing_inputs_key(self):
        """Should reject schema missing 'inputs' key entirely."""
        schema = {
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "inputs" in str(exc_info.value).lower()
    
    def test_raises_error_for_missing_outputs_key(self):
        """Should reject schema missing 'outputs' key entirely."""
        schema = {
            "inputs": [{"name": "x", "type": "str", "desc": "Input"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "outputs" in str(exc_info.value).lower()
    
    def test_raises_error_for_duplicate_field_names_in_inputs(self):
        """Should reject duplicate names within inputs."""
        schema = {
            "inputs": [
                {"name": "text", "type": "str", "desc": "First"},
                {"name": "text", "type": "str", "desc": "Second"}
            ],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "duplicate" in str(exc_info.value).lower()
        assert "text" in str(exc_info.value).lower()
    
    def test_raises_error_for_duplicate_field_names_across_inputs_outputs(self):
        """Should reject same name used in both inputs and outputs."""
        schema = {
            "inputs": [{"name": "value", "type": "str", "desc": "Input value"}],
            "outputs": [{"name": "value", "type": "str", "desc": "Output value"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "duplicate" in str(exc_info.value).lower()
    
    def test_raises_error_for_python_reserved_word_as_field_name(self):
        """Should reject Python reserved words as field names."""
        reserved_words = ["class", "def", "return", "import", "from", "if", "else", "for", "while", "try", "except", "with", "as", "lambda", "yield", "global", "nonlocal", "assert", "pass", "break", "continue", "raise", "finally", "del", "in", "is", "not", "and", "or", "True", "False", "None"]
        
        for word in reserved_words:
            schema = {
                "inputs": [{"name": word, "type": "str", "desc": "Invalid"}],
                "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
            }
            
            with pytest.raises(SchemaValidationError) as exc_info:
                DynamicSignatureFactory.create_signature("Invalid", schema)
            
            assert "reserved" in str(exc_info.value).lower() or "invalid" in str(exc_info.value).lower()
    
    def test_raises_error_for_invalid_field_name_format(self):
        """Should reject field names that aren't valid Python identifiers."""
        invalid_names = [
            "123start",      # starts with number
            "has-hyphen",    # contains hyphen
            "has space",     # contains space
            "has.dot",       # contains dot
            "",              # empty string
            "has@symbol",    # contains special char
        ]
        
        for name in invalid_names:
            schema = {
                "inputs": [{"name": name, "type": "str", "desc": "Invalid"}],
                "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
            }
            
            with pytest.raises(SchemaValidationError):
                DynamicSignatureFactory.create_signature("Invalid", schema)
    
    def test_raises_error_for_invalid_type(self):
        """Should reject unknown type values."""
        schema = {
            "inputs": [{"name": "x", "type": "invalid_type", "desc": "Bad type"}],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "type" in str(exc_info.value).lower()
    
    def test_raises_error_for_missing_field_name(self):
        """Should reject field without name."""
        schema = {
            "inputs": [{"type": "str", "desc": "Missing name"}],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError):
            DynamicSignatureFactory.create_signature("Invalid", schema)
    
    def test_raises_error_for_missing_field_desc(self):
        """Should reject field without description."""
        schema = {
            "inputs": [{"name": "x", "type": "str"}],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError):
            DynamicSignatureFactory.create_signature("Invalid", schema)
    
    def test_raises_error_for_too_many_inputs(self):
        """Should reject more than 10 input fields."""
        schema = {
            "inputs": [{"name": f"input_{i}", "type": "str", "desc": f"Input {i}"} for i in range(11)],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "10" in str(exc_info.value) or "maximum" in str(exc_info.value).lower()
    
    def test_raises_error_for_too_many_outputs(self):
        """Should reject more than 10 output fields."""
        schema = {
            "inputs": [{"name": "x", "type": "str", "desc": "Input"}],
            "outputs": [{"name": f"output_{i}", "type": "str", "desc": f"Output {i}"} for i in range(11)]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "10" in str(exc_info.value) or "maximum" in str(exc_info.value).lower()
    
    def test_raises_error_for_field_name_too_long(self):
        """Should reject field names over 50 characters."""
        schema = {
            "inputs": [{"name": "a" * 51, "type": "str", "desc": "Too long name"}],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "50" in str(exc_info.value) or "length" in str(exc_info.value).lower()
    
    def test_raises_error_for_description_too_long(self):
        """Should reject descriptions over 200 characters."""
        schema = {
            "inputs": [{"name": "x", "type": "str", "desc": "a" * 201}],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.create_signature("Invalid", schema)
        
        assert "200" in str(exc_info.value) or "description" in str(exc_info.value).lower()
    
    # Edge Cases
    def test_handles_all_supported_types(self):
        """Should accept all four supported types."""
        schema = {
            "inputs": [
                {"name": "text_input", "type": "str", "desc": "String input"},
                {"name": "count_input", "type": "int", "desc": "Integer input"},
                {"name": "price_input", "type": "float", "desc": "Float input"},
                {"name": "flag_input", "type": "bool", "desc": "Boolean input"}
            ],
            "outputs": [{"name": "result", "type": "str", "desc": "Output"}]
        }
        
        Sig = DynamicSignatureFactory.create_signature("AllTypes", schema)
        
        assert hasattr(Sig, 'text_input')
        assert hasattr(Sig, 'count_input')
        assert hasattr(Sig, 'price_input')
        assert hasattr(Sig, 'flag_input')
    
    def test_handles_underscores_in_field_names(self):
        """Should accept field names with underscores."""
        schema = {
            "inputs": [{"name": "user_email_address", "type": "str", "desc": "Email"}],
            "outputs": [{"name": "is_valid_email", "type": "bool", "desc": "Valid?"}]
        }
        
        Sig = DynamicSignatureFactory.create_signature("EmailValidator", schema)
        
        assert hasattr(Sig, 'user_email_address')
        assert hasattr(Sig, 'is_valid_email')
    
    def test_handles_maximum_allowed_fields(self):
        """Should accept exactly 10 inputs and 10 outputs."""
        schema = {
            "inputs": [{"name": f"input_{i}", "type": "str", "desc": f"Input {i}"} for i in range(10)],
            "outputs": [{"name": f"output_{i}", "type": "str", "desc": f"Output {i}"} for i in range(10)]
        }
        
        Sig = DynamicSignatureFactory.create_signature("MaxFields", schema)
        
        for i in range(10):
            assert hasattr(Sig, f'input_{i}')
            assert hasattr(Sig, f'output_{i}')


class TestValidateSchema:
    """Tests for DynamicSignatureFactory.validate_schema() standalone validation."""
    
    def test_valid_schema_passes(self):
        """Should not raise for valid schema."""
        schema = {
            "inputs": [{"name": "x", "type": "str", "desc": "Input"}],
            "outputs": [{"name": "y", "type": "str", "desc": "Output"}]
        }
        
        # Should not raise
        DynamicSignatureFactory.validate_schema(schema)
    
    def test_returns_detailed_errors(self):
        """Should return all validation errors, not just first."""
        schema = {
            "inputs": [
                {"name": "123bad", "type": "invalid", "desc": ""},  # 3 errors
                {"name": "class", "type": "str", "desc": "Reserved word"}  # 1 error
            ],
            "outputs": []  # 1 error
        }
        
        with pytest.raises(SchemaValidationError) as exc_info:
            DynamicSignatureFactory.validate_schema(schema)
        
        error = exc_info.value
        # Should contain multiple error details
        assert hasattr(error, 'errors') or len(str(error)) > 50
