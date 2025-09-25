"""
Data factory module.
Generates realistic synthetic data based on column types and semantic patterns.
"""

import random
import uuid
import re
from datetime import datetime, timedelta, date, time
from decimal import Decimal
from typing import Any, Optional, Dict, List
import faker
import structlog

from ..core.schema_discovery import ColumnInfo
from ..utils.exceptions import DataGenerationError

logger = structlog.get_logger(__name__)


class DataFactory:
    """Factory for generating realistic synthetic data."""
    
    def __init__(self, locale: str = 'en_US', null_probability: float = 0.05):
        """
        Initialize data factory.
        
        Args:
            locale: Faker locale for generating localized data
            null_probability: Probability of generating NULL values for nullable columns
        """
        self.fake = faker.Faker(locale)
        self.null_probability = null_probability
        
        # Pattern mappings for intelligent column name recognition
        self.column_patterns = {
            'email': [r'.*email.*', r'.*e_mail.*', r'.*emailaddress.*'],
            'phone': [r'.*phone.*', r'.*telephone.*', r'.*mobile.*', r'.*cell.*'],
            'url': [r'.*url.*', r'.*website.*', r'.*homepage.*'],
            'first_name': [r'.*firstname.*', r'.*fname.*', r'.*first_name.*'],
            'last_name': [r'.*lastname.*', r'.*lname.*', r'.*last_name.*', r'.*surname.*'],
            'middle_name': [r'.*middlename.*', r'.*mname.*', r'.*middle_name.*'],
            'full_name': [r'^name$', r'.*fullname.*', r'.*full_name.*'],
            'address': [r'.*address.*line.*1.*', r'.*addr.*1.*', r'.*street.*'],
            'address2': [r'.*address.*line.*2.*', r'.*addr.*2.*'],
            'city': [r'.*city.*'],
            'state': [r'.*state.*', r'.*province.*'],
            'postal': [r'.*postal.*', r'.*zip.*', r'.*postcode.*'],
            'country': [r'.*country.*'],
            'company': [r'.*company.*', r'.*organization.*', r'.*org.*'],
            'title': [r'.*title.*'],
            'job': [r'.*job.*', r'.*position.*', r'.*role.*'],
            'description': [r'.*description.*', r'.*desc.*', r'.*comment.*'],
            'price': [r'.*price.*', r'.*cost.*', r'.*amount.*', r'.*total.*', r'.*subtotal.*'],
            'quantity': [r'.*quantity.*', r'.*qty.*', r'.*count.*'],
            'weight': [r'.*weight.*'],
            'size': [r'.*size.*'],
            'color': [r'.*color.*', r'.*colour.*'],
            'date_created': [r'.*created.*', r'.*createdate.*'],
            'date_modified': [r'.*modified.*', r'.*modifieddate.*', r'.*updated.*'],
            'date_start': [r'.*start.*date.*', r'.*begin.*date.*'],
            'date_end': [r'.*end.*date.*', r'.*expiry.*', r'.*expires.*'],
            'status': [r'.*status.*'],
            'flag': [r'.*flag.*', r'.*enabled.*', r'.*active.*', r'.*deleted.*'],
            'id': [r'.*id$', r'.*_id$'],
            'code': [r'.*code.*', r'.*number.*'],
        }
        
        # Predefined value sets
        self.value_sets = {
            'colors': ['Black', 'White', 'Red', 'Blue', 'Green', 'Yellow', 'Orange', 'Purple', 
                      'Pink', 'Brown', 'Gray', 'Silver', 'Gold'],
            'sizes': ['XS', 'S', 'M', 'L', 'XL', 'XXL', '2XL', '3XL'],
            'statuses': ['Active', 'Inactive', 'Pending', 'Completed', 'Cancelled', 'Draft'],
            'titles': ['Mr.', 'Mrs.', 'Ms.', 'Dr.', 'Prof.', 'Sr.', 'Jr.'],
            'units': ['EA', 'LB', 'KG', 'CM', 'IN', 'FT', 'M'],
        }
        
        logger.info("Data factory initialized", locale=locale, null_probability=null_probability)
    
    def generate_value(self, column: ColumnInfo, table_name: str = '') -> Any:
        """
        Generate appropriate value for a column based on its properties.
        
        Args:
            column: Column information
            table_name: Name of the table (for context-aware generation)
            
        Returns:
            Generated value appropriate for the column
        """
        # Handle nullable columns
        if column.is_nullable and random.random() < self.null_probability:
            return None
        
        # Skip identity and computed columns
        if column.is_identity or column.is_computed:
            return None
        
        try:
            # Generate based on semantic pattern matching
            semantic_value = self._generate_by_semantic_pattern(column.name, table_name)
            if semantic_value is not None:
                return self._constrain_value(semantic_value, column)
            
            # Generate based on data type
            return self._generate_by_data_type(column)
            
        except Exception as e:
            logger.warning("Error generating value", 
                         column=column.name, error=str(e))
            return self._generate_fallback_value(column)
    
    def _generate_by_semantic_pattern(self, column_name: str, table_name: str) -> Optional[Any]:
        """Generate value based on semantic pattern matching of column name."""
        col_lower = column_name.lower()
        table_lower = table_name.lower()
        
        # Email patterns
        if self._matches_patterns(col_lower, self.column_patterns['email']):
            return self.fake.email()
        
        # Phone patterns
        if self._matches_patterns(col_lower, self.column_patterns['phone']):
            return self.fake.phone_number()
        
        # URL patterns
        if self._matches_patterns(col_lower, self.column_patterns['url']):
            return self.fake.url()
        
        # Name patterns
        if self._matches_patterns(col_lower, self.column_patterns['first_name']):
            return self.fake.first_name()
        
        if self._matches_patterns(col_lower, self.column_patterns['last_name']):
            return self.fake.last_name()
        
        if self._matches_patterns(col_lower, self.column_patterns['middle_name']):
            return self.fake.first_name() if random.random() > 0.3 else None
        
        if self._matches_patterns(col_lower, self.column_patterns['full_name']):
            return self._generate_context_aware_name(table_lower)
        
        # Address patterns
        if self._matches_patterns(col_lower, self.column_patterns['address']):
            return self.fake.street_address()
        
        if self._matches_patterns(col_lower, self.column_patterns['address2']):
            return self.fake.secondary_address() if random.random() > 0.7 else None
        
        if self._matches_patterns(col_lower, self.column_patterns['city']):
            return self.fake.city()
        
        if self._matches_patterns(col_lower, self.column_patterns['state']):
            return self.fake.state()
        
        if self._matches_patterns(col_lower, self.column_patterns['postal']):
            return self.fake.postcode()
        
        if self._matches_patterns(col_lower, self.column_patterns['country']):
            return self.fake.country()
        
        # Business patterns
        if self._matches_patterns(col_lower, self.column_patterns['company']):
            return self.fake.company()
        
        if self._matches_patterns(col_lower, self.column_patterns['title']):
            return random.choice(self.value_sets['titles']) if random.random() > 0.5 else None
        
        if self._matches_patterns(col_lower, self.column_patterns['job']):
            return self.fake.job()
        
        # Product/Item specific patterns
        if self._matches_patterns(col_lower, self.column_patterns['color']):
            return random.choice(self.value_sets['colors']) if random.random() > 0.3 else None
        
        if self._matches_patterns(col_lower, self.column_patterns['size']):
            return random.choice(self.value_sets['sizes']) if random.random() > 0.4 else None
        
        # Date patterns
        if self._matches_patterns(col_lower, self.column_patterns['date_created']):
            return self.fake.date_time_between(start_date='-2y', end_date='-30d')
        
        if self._matches_patterns(col_lower, self.column_patterns['date_modified']):
            return self.fake.date_time_between(start_date='-30d', end_date='now')
        
        if self._matches_patterns(col_lower, self.column_patterns['date_start']):
            return self.fake.date_time_between(start_date='-1y', end_date='+30d')
        
        if self._matches_patterns(col_lower, self.column_patterns['date_end']):
            return self.fake.date_time_between(start_date='+30d', end_date='+2y') if random.random() > 0.4 else None
        
        # Numeric patterns
        if self._matches_patterns(col_lower, self.column_patterns['price']):
            return round(random.uniform(1.0, 10000.0), 2)
        
        if self._matches_patterns(col_lower, self.column_patterns['quantity']):
            return random.randint(1, 1000)
        
        if self._matches_patterns(col_lower, self.column_patterns['weight']):
            return round(random.uniform(0.1, 100.0), 2)
        
        # Status and flag patterns
        if self._matches_patterns(col_lower, self.column_patterns['status']):
            return random.choice(self.value_sets['statuses'])
        
        if self._matches_patterns(col_lower, self.column_patterns['flag']):
            return random.choice([0, 1, True, False])
        
        # Description patterns
        if self._matches_patterns(col_lower, self.column_patterns['description']):
            return self.fake.text(max_nb_chars=200)
        
        # Code patterns
        if self._matches_patterns(col_lower, self.column_patterns['code']):
            return self._generate_code_pattern(table_lower)
        
        return None
    
    def _generate_by_data_type(self, column: ColumnInfo) -> Any:
        """Generate value based on SQL Server data type."""
        data_type = column.data_type.lower()
        
        # String types
        if data_type in ['varchar', 'nvarchar', 'char', 'nchar']:
            max_len = column.max_length or 50
            if max_len <= 5:
                return self.fake.lexify(text='?' * max_len).upper()
            elif max_len <= 20:
                return self.fake.word()[:max_len]
            elif max_len <= 100:
                return self.fake.sentence()[:max_len]
            else:
                return self.fake.text(max_nb_chars=min(max_len, 500))
        
        elif data_type in ['text', 'ntext']:
            return self.fake.text(max_nb_chars=1000)
        
        # Integer types
        elif data_type == 'tinyint':
            return random.randint(0, 255)
        elif data_type == 'smallint':
            return random.randint(-32768, 32767)
        elif data_type == 'int':
            return random.randint(1, 2147483647)
        elif data_type == 'bigint':
            return random.randint(1, 9223372036854775807)
        
        # Decimal types
        elif data_type in ['decimal', 'numeric']:
            precision = column.numeric_precision or 10
            scale = column.numeric_scale or 2
            max_val = 10 ** (precision - scale)
            return round(random.uniform(0.01, max_val), scale)
        
        elif data_type in ['money', 'smallmoney']:
            return round(random.uniform(0.01, 100000.0), 2)
        
        elif data_type == 'float':
            return random.uniform(0.0, 1000000.0)
        
        elif data_type == 'real':
            return random.uniform(0.0, 100000.0)
        
        # Boolean type
        elif data_type == 'bit':
            return random.choice([0, 1])
        
        # Date/Time types
        elif data_type in ['datetime', 'datetime2']:
            return self.fake.date_time_between(start_date='-5y', end_date='now')
        
        elif data_type == 'smalldatetime':
            return self.fake.date_time_between(start_date='-2y', end_date='now')
        
        elif data_type == 'date':
            return self.fake.date_between(start_date='-5y', end_date='today')
        
        elif data_type == 'time':
            return self.fake.time()
        
        elif data_type == 'datetimeoffset':
            return self.fake.date_time_between(start_date='-2y', end_date='now')
        
        # GUID type
        elif data_type == 'uniqueidentifier':
            return str(uuid.uuid4())
        
        # Binary types
        elif data_type in ['binary', 'varbinary']:
            length = column.max_length or 50
            return bytes(random.getrandbits(8) for _ in range(min(length, 100)))
        
        elif data_type == 'image':
            return bytes(random.getrandbits(8) for _ in range(100))
        
        # XML type
        elif data_type == 'xml':
            return f'<data>{self.fake.word()}</data>'
        
        # Geography/Geometry types
        elif data_type in ['geography', 'geometry']:
            return None  # These require special handling
        
        # Fallback
        else:
            return self.fake.word()
    
    def _generate_context_aware_name(self, table_name: str) -> str:
        """Generate contextually appropriate names based on table."""
        if 'product' in table_name:
            categories = ['Pro', 'Ultra', 'Premium', 'Standard', 'Basic']
            materials = ['Steel', 'Carbon', 'Titanium', 'Aluminum', 'Composite']
            return f"{random.choice(categories)} {random.choice(materials)} {self.fake.word().title()}"
        
        elif 'customer' in table_name or 'person' in table_name:
            return self.fake.name()
        
        elif 'company' in table_name or 'vendor' in table_name:
            return self.fake.company()
        
        elif 'category' in table_name:
            return f"{self.fake.word().title()} Category"
        
        else:
            return self.fake.word().title()
    
    def _generate_code_pattern(self, table_name: str) -> str:
        """Generate appropriate code patterns based on table context."""
        if 'product' in table_name:
            return f"PR-{random.randint(10000, 99999)}"
        elif 'customer' in table_name:
            return f"CUST-{random.randint(1000, 9999)}"
        elif 'order' in table_name:
            return f"ORD-{random.randint(100000, 999999)}"
        elif 'invoice' in table_name:
            return f"INV-{random.randint(100000, 999999)}"
        else:
            return f"{self.fake.lexify(text='???').upper()}-{random.randint(1000, 9999)}"
    
    def _matches_patterns(self, text: str, patterns: List[str]) -> bool:
        """Check if text matches any of the given regex patterns."""
        return any(re.match(pattern, text, re.IGNORECASE) for pattern in patterns)
    
    def _constrain_value(self, value: Any, column: ColumnInfo) -> Any:
        """Constrain generated value to column specifications."""
        if value is None:
            return value
        
        # String length constraints
        if isinstance(value, str) and column.max_length:
            if len(value) > column.max_length:
                return value[:column.max_length]
        
        # Numeric precision constraints
        if isinstance(value, (int, float, Decimal)) and column.data_type.lower() in ['decimal', 'numeric']:
            if column.numeric_precision and column.numeric_scale:
                # Convert to string, truncate, and convert back
                str_val = str(value)
                if '.' in str_val:
                    integer_part, decimal_part = str_val.split('.')
                    max_integer_digits = column.numeric_precision - column.numeric_scale
                    
                    if len(integer_part) > max_integer_digits:
                        integer_part = integer_part[:max_integer_digits]
                    
                    decimal_part = decimal_part[:column.numeric_scale]
                    value = float(f"{integer_part}.{decimal_part}")
        
        return value
    
    def _generate_fallback_value(self, column: ColumnInfo) -> Any:
        """Generate a safe fallback value when other methods fail."""
        data_type = column.data_type.lower()
        
        if data_type in ['varchar', 'nvarchar', 'char', 'nchar', 'text', 'ntext']:
            return 'DefaultValue'
        elif data_type in ['int', 'bigint', 'smallint', 'tinyint']:
            return 1
        elif data_type in ['decimal', 'numeric', 'money', 'smallmoney', 'float', 'real']:
            return 1.0
        elif data_type == 'bit':
            return 0
        elif data_type in ['datetime', 'datetime2', 'smalldatetime', 'date']:
            return datetime.now()
        elif data_type == 'uniqueidentifier':
            return str(uuid.uuid4())
        else:
            return None
    
    def generate_batch(self, columns: List[ColumnInfo], table_name: str, batch_size: int) -> List[tuple]:
        """
        Generate a batch of rows for bulk insertion.
        
        Args:
            columns: List of column information
            table_name: Name of the table
            batch_size: Number of rows to generate
            
        Returns:
            List of tuples containing generated row data
        """
        logger.debug("Generating batch", table=table_name, batch_size=batch_size)
        
        batch_data = []
        for _ in range(batch_size):
            row = []
            for column in columns:
                if not column.is_identity and not column.is_computed:
                    value = self.generate_value(column, table_name)
                    row.append(value)
            batch_data.append(tuple(row))
        
        return batch_data
