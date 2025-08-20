-- FIXED SCHEMA DESIGN FOR SPECGEN PARAGRAPH IMPORT
-- Addresses the duplicate paragraph ID issue by using proper composite keys

-- First, let's understand the problem:
-- Original SpecGen uses:
-- - Panel ID: like "4100ESSuppressionDiv16" 
-- - Paragraph numbering within each panel: P0001, P0002, etc.
-- - Full paragraph ID should be: "P0001_4100ESSuppressionDiv16"

-- The issue is that paragraph_id alone is not unique globally,
-- it's only unique within a panel context.

-- SOLUTION: Use composite primary key (panel_id, paragraph_number)
-- and keep paragraph_id as a computed/generated field

-- Drop existing constraints
ALTER TABLE paragraphs DROP CONSTRAINT IF EXISTS paragraphs_paragraph_id_unique;

-- Add new columns for proper identification
ALTER TABLE paragraphs 
ADD COLUMN IF NOT EXISTS paragraph_number INTEGER,
ADD COLUMN IF NOT EXISTS panel_paragraph_id VARCHAR(50), -- e.g., "P0001"
ADD COLUMN IF NOT EXISTS full_paragraph_id VARCHAR(100); -- e.g., "P0001_4100ESSuppressionDiv16"

-- Create a composite unique constraint
ALTER TABLE paragraphs 
ADD CONSTRAINT paragraphs_panel_paragraph_unique 
UNIQUE (panel_id, paragraph_number);

-- Create index for better performance
CREATE INDEX IF NOT EXISTS idx_paragraphs_panel_paragraph 
ON paragraphs (panel_id, paragraph_number);

-- Create index on full_paragraph_id for lookups
CREATE INDEX IF NOT EXISTS idx_paragraphs_full_id 
ON paragraphs (full_paragraph_id);

-- Add comments to clarify the schema
COMMENT ON COLUMN paragraphs.paragraph_id IS 'Legacy field - may contain duplicates across panels';
COMMENT ON COLUMN paragraphs.paragraph_number IS 'Sequential number within panel (1, 2, 3...)';
COMMENT ON COLUMN paragraphs.panel_paragraph_id IS 'Panel-specific ID like P0001, P0002';
COMMENT ON COLUMN paragraphs.full_paragraph_id IS 'Globally unique ID like P0001_4100ESSuppressionDiv16';
COMMENT ON COLUMN paragraphs.panel_id IS 'UUID reference to panels table';

-- Function to generate full_paragraph_id automatically
CREATE OR REPLACE FUNCTION generate_full_paragraph_id()
RETURNS TRIGGER AS $$
DECLARE
    panel_name VARCHAR(100);
BEGIN
    -- Get the panel_id from panels table
    SELECT p.panel_id INTO panel_name 
    FROM panels p 
    WHERE p.id = NEW.panel_id;
    
    -- Generate full_paragraph_id
    NEW.full_paragraph_id := NEW.panel_paragraph_id || '_' || panel_name;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create trigger to auto-generate full_paragraph_id
DROP TRIGGER IF EXISTS trigger_generate_full_paragraph_id ON paragraphs;
CREATE TRIGGER trigger_generate_full_paragraph_id
    BEFORE INSERT OR UPDATE ON paragraphs
    FOR EACH ROW
    EXECUTE FUNCTION generate_full_paragraph_id();

-- Validation function to ensure data consistency
CREATE OR REPLACE FUNCTION validate_paragraph_data()
RETURNS TRIGGER AS $$
BEGIN
    -- Ensure paragraph_number is positive
    IF NEW.paragraph_number <= 0 THEN
        RAISE EXCEPTION 'paragraph_number must be positive, got %', NEW.paragraph_number;
    END IF;
    
    -- Ensure panel_paragraph_id follows pattern P#### 
    IF NEW.panel_paragraph_id !~ '^P[0-9]{4}$' THEN
        RAISE EXCEPTION 'panel_paragraph_id must follow pattern P####, got %', NEW.panel_paragraph_id;
    END IF;
    
    -- Ensure paragraph_number matches the number in panel_paragraph_id
    IF NEW.paragraph_number != CAST(SUBSTRING(NEW.panel_paragraph_id FROM 2) AS INTEGER) THEN
        RAISE EXCEPTION 'paragraph_number % does not match panel_paragraph_id %', 
                       NEW.paragraph_number, NEW.panel_paragraph_id;
    END IF;
    
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create validation trigger
DROP TRIGGER IF EXISTS trigger_validate_paragraph_data ON paragraphs;
CREATE TRIGGER trigger_validate_paragraph_data
    BEFORE INSERT OR UPDATE ON paragraphs
    FOR EACH ROW
    EXECUTE FUNCTION validate_paragraph_data();

-- View for easy querying with panel information
CREATE OR REPLACE VIEW paragraphs_with_panel AS
SELECT 
    para.id,
    para.paragraph_number,
    para.panel_paragraph_id,
    para.full_paragraph_id,
    para.paragraph_id as legacy_paragraph_id,
    para.content,
    para.level,
    para.order as paragraph_order,
    para.style_name,
    para.selected_by_default,
    para.date_created,
    pan.panel_id as panel_code,
    pan.name as panel_name,
    pan.description as panel_description
FROM paragraphs para
JOIN panels pan ON para.panel_id = pan.id
ORDER BY pan.panel_id, para.paragraph_number;

-- Summary view for quick panel statistics
CREATE OR REPLACE VIEW panel_paragraph_summary AS
SELECT 
    pan.panel_id,
    pan.name as panel_name,
    COUNT(para.id) as paragraph_count,
    MIN(para.paragraph_number) as min_paragraph_num,
    MAX(para.paragraph_number) as max_paragraph_num,
    MIN(para.date_created) as first_import,
    MAX(para.date_created) as last_import
FROM panels pan
LEFT JOIN paragraphs para ON pan.id = para.panel_id
GROUP BY pan.id, pan.panel_id, pan.name
ORDER BY paragraph_count DESC;

-- Function to check for numbering gaps in a panel
CREATE OR REPLACE FUNCTION check_paragraph_gaps(panel_uuid UUID)
RETURNS TABLE(missing_numbers INTEGER[]) AS $$
DECLARE
    min_num INTEGER;
    max_num INTEGER;
    existing_nums INTEGER[];
    all_nums INTEGER[];
    missing INTEGER[];
BEGIN
    -- Get the range of paragraph numbers for this panel
    SELECT MIN(paragraph_number), MAX(paragraph_number)
    INTO min_num, max_num
    FROM paragraphs
    WHERE panel_id = panel_uuid;
    
    IF min_num IS NULL THEN
        -- No paragraphs for this panel
        RETURN;
    END IF;
    
    -- Get existing paragraph numbers
    SELECT ARRAY_AGG(paragraph_number ORDER BY paragraph_number)
    INTO existing_nums
    FROM paragraphs
    WHERE panel_id = panel_uuid;
    
    -- Generate complete sequence
    SELECT ARRAY_AGG(generate_series)
    INTO all_nums
    FROM generate_series(min_num, max_num);
    
    -- Find missing numbers
    SELECT ARRAY_AGG(num ORDER BY num)
    INTO missing
    FROM (
        SELECT unnest(all_nums) as num
        EXCEPT
        SELECT unnest(existing_nums)
    ) gaps;
    
    RETURN QUERY SELECT missing;
END;
$$ LANGUAGE plpgsql;