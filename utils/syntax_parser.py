import re
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from sqlalchemy import select, and_, or_, not_, func
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.sql import Select


class SearchQueryParser:
    """
    Parses GitHub-style search queries into SQLAlchemy conditions.

    Supports:
    - Field filters: author:john, status:open
    - Operators: created:>2024-01-01, priority:>=3
    - Negation: -status:closed, -author:jane
    - Multiple values (OR): author:john,jane
    - Date parsing: created:2024-01-01, updated:>last-week
    - Quoted values with spaces: name:"Accel Synchron"
    - Partial match (default): effect:destroy
    - Exact match: effect:=destroy
    - Free-text search: remaining words search across text fields
    """

    # Regex pattern to match field:value pairs (handles quoted values with spaces)
    FIELD_PATTERN = re.compile(r'(-?)(\w+):(=?)(?:"([^"]*)"|\'([^\']*)\'|([^\s]+))')

    def __init__(self, field_mappings: Dict[str, Any], text_fields: List[Any], relationship_fields: Optional[Dict[str, tuple]] = None):
        """
        Initialize the parser.

        Args:
            field_mappings: Dict mapping search field names to SQLAlchemy column objects
                           e.g., {'author': User.username, 'status': Issue.status}
            text_fields: List of SQLAlchemy columns to search for free-text terms
                        e.g., [Issue.title, Issue.description]
            relationship_fields: Dict mapping field names to (relationship_attr, target_column) tuples
                                e.g., {'archetype': (Card.archetypes, Archetype.name)}
        """
        self.field_mappings = field_mappings
        self.text_fields = text_fields
        self.relationship_fields = relationship_fields or {}

    def parse(self, query_string: str) -> Dict[str, Any]:
        """
        Parse a search query string into structured tokens.

        Returns:
            Dict with 'filters' (list of parsed field filters) and 'freetext' (list of words)
        """
        if not query_string:
            return {'filters': [], 'freetext': []}

        filters = []
        remaining_text = query_string

        # In the parse method, update this section:
        for match in self.FIELD_PATTERN.finditer(query_string):
            negated = match.group(1) == '-'
            field = match.group(2)
            operator = match.group(3)  # The = if present
            # Get value from whichever group matched (double quotes, single quotes, or unquoted)
            value = match.group(4) or match.group(5) or match.group(6)

            # Prepend operator if it exists
            if operator:
                value = operator + value

            # Only process if field is in our allowed mappings or relationship fields
            if field in self.field_mappings or field in self.relationship_fields:
                filters.append({
                    'field': field,
                    'value': value,
                    'negated': negated
                })

            # Remove this match from the remaining text
            remaining_text = remaining_text.replace(match.group(0), '', 1)

        # Split remaining text into words for free-text search
        freetext = [word.strip() for word in remaining_text.split() if word.strip()]

        print("Filters:", filters, "freetext:", freetext)
        return {'filters': filters, 'freetext': freetext}

    def build_conditions(self, parsed: Dict[str, Any]) -> List[Any]:
        """
        Convert parsed tokens into SQLAlchemy filter conditions.

        Returns:
            List of SQLAlchemy conditions to be combined with AND
        """
        conditions = []

        # Process field filters
        for filter_item in parsed['filters']:
            field = filter_item['field']
            value = filter_item['value']
            negated = filter_item['negated']

            # Check if this is a relationship field
            if field in self.relationship_fields:
                # For relationship fields, we expect explicit joins to be set up
                # and the last element is the target column to filter on
                _, _, _, target_column = self.relationship_fields[field]
                condition = self._build_field_condition(target_column, value)
            else:
                column = self.field_mappings[field]
                condition = self._build_field_condition(column, value)

            if negated:
                condition = not_(condition)

            conditions.append(condition)

        # Process free-text search
        if parsed['freetext']:
            text_conditions = []
            for term in parsed['freetext']:
                # Search across all text fields (OR within each term)
                term_conditions = [
                    field.ilike(f"%{term}%")
                    for field in self.text_fields
                ]
                text_conditions.append(or_(*term_conditions))

            # All terms must match (AND between terms)
            conditions.extend(text_conditions)

        return conditions

    def _build_field_condition(self, column: Any, value: str) -> Any:
        """
        Build a condition for a specific field based on the value syntax.
        """
        # Check for exact match operator (=) and strip it
        exact_match = False
        if value.startswith('='):
            exact_match = True
            value = value[1:]

        # Check for comparison operators (but not =)
        operator_match = re.match(r'^([><]=?|!=)(.+)$', value)

        if operator_match:
            operator = operator_match.group(1)
            operand = operator_match.group(2)

            # Try to parse as date
            parsed_date = self._parse_date(operand)
            if parsed_date:
                operand = parsed_date
            # Try to parse as number
            elif operand.replace('.', '', 1).replace('-', '', 1).isdigit():
                operand = float(operand) if '.' in operand else int(operand)

            return self._apply_operator(column, operator, operand)

        # If exact match was specified, return equality
        if exact_match:
            # Try to parse as number first
            if value.replace('.', '', 1).replace('-', '', 1).isdigit():
                numeric_value = float(value) if '.' in value else int(value)
                return column == numeric_value
            return column == value

        # Check for multiple values (OR logic) - only split if it looks like a list
        # Check for multiple values (OR logic) - only split if it looks like a list
        # Check for multiple values (OR logic)
        # Check for multiple values (OR logic)
        if ',' in value:
            # First check if all parts are numeric (for cases like "1, 2, 3")
            values = [v.strip() for v in value.split(',') if v.strip()]
            all_numeric = all(v.replace('.', '', 1).replace('-', '', 1).isdigit() for v in values)

            if all_numeric:
                # Numeric IN clause regardless of spacing
                numeric_values = [float(v) if '.' in v else int(v) for v in values]
                return column.in_(numeric_values)

            # Not all numeric - check if it's a text phrase vs a list
            has_comma_space = ', ' in value
            trailing_comma = value.rstrip().endswith(',')

            if has_comma_space or trailing_comma:
                # Text phrase with commas - don't split
                return column.ilike(f"%{value}%")

            # Text list like attribute:DARK,LIGHT (no spaces, no trailing comma)
            return or_(*[column.ilike(f"%{v}%") for v in values])

        # Try to parse as date
        parsed_date = self._parse_date(value)
        if parsed_date:
            # For dates without operators, match the entire day
            return and_(
                column >= parsed_date,
                column < self._add_days(parsed_date, 1)
            )

        # Try to parse as number for exact match
        if value.replace('.', '', 1).replace('-', '', 1).isdigit():
            numeric_value = float(value) if '.' in value else int(value)
            return column == numeric_value

        # Default: partial text match (LIKE)
        return column.ilike(f"%{value}%")

    def _apply_operator(self, column: Any, operator: str, operand: Any) -> Any:
        """Apply comparison operator to column and operand."""
        operators = {
            '>': lambda c, v: c > v,
            '>=': lambda c, v: c >= v,
            '<': lambda c, v: c < v,
            '<=': lambda c, v: c <= v,
            '!=': lambda c, v: c != v,
        }

        if operator in operators:
            return operators[operator](column, operand)

        raise ValueError(f"Unsupported operator: {operator}")

    def _parse_date(self, value: str) -> Optional[datetime]:
        """
        Parse various date formats.

        Supports:
        - ISO format: 2024-01-01
        - Relative: today, yesterday
        """
        # Try ISO format
        for fmt in ['%Y-%m-%d', '%Y/%m/%d', '%Y-%m-%d %H:%M:%S']:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue

        # Handle relative dates
        now = datetime.now()
        relative_dates = {
            'today': now.replace(hour=0, minute=0, second=0, microsecond=0),
            'yesterday': now.replace(hour=0, minute=0, second=0, microsecond=0),
        }

        if value.lower() in relative_dates:
            date = relative_dates[value.lower()]
            if value.lower() == 'yesterday':
                date = self._add_days(date, -1)
            return date

        return None

    def _add_days(self, date: datetime, days: int) -> datetime:
        """Add days to a datetime."""
        return date + timedelta(days=days)

    def apply_to_query(self, query: Select, query_string: str) -> Select:
        """
        Apply search query to a SQLAlchemy Select statement.

        Args:
            query: Base SQLAlchemy query
            query_string: Search query string

        Returns:
            Modified query with WHERE conditions applied
        """
        parsed = self.parse(query_string)
        conditions = self.build_conditions(parsed)

        if conditions:
            return query.where(and_(*conditions))

        return query
