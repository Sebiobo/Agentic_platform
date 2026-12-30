# PostgreSQL text columns cannot store the NUL character.
NO_NUL = r"^[^\x00]*$"
