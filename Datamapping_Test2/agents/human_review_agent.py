import json
import streamlit as st
from typing import Dict, List, Any, Optional
from datetime import datetime
import os

from core.logging_config import logger
from core.config import config

class HumanReviewAgent:
    """Agent responsible for human-in-the-loop review of mappings"""
    
    def __init__(self):
        self.pending_reviews = []
        self.approved_mappings = []
        self.rejected_mappings = []
    
    async def queue_for_review(self, mappings: List[Dict[str, Any]], 
                              confidence_threshold: float = None) -> List[Dict[str, Any]]:
        """
        Queue mappings for human review based on confidence threshold
        
        Args:
            mappings: List of mapping results
            confidence_threshold: Threshold below which mappings need review
            
        Returns:
            List of mappings that need human review
        """
        try:
            threshold = confidence_threshold or config.CONFIDENCE_THRESHOLD
            logger.info(f"Queuing mappings for review with threshold {threshold}")
            
            review_needed = []
            auto_approved = []
            
            for mapping in mappings:
                confidence = mapping.get('confidence', 0.0)
                
                if confidence < threshold:
                    # Add metadata for review
                    mapping['review_status'] = 'pending'
                    mapping['queued_at'] = datetime.utcnow().isoformat()
                    review_needed.append(mapping)
                else:
                    # Auto-approve high confidence mappings
                    mapping['review_status'] = 'auto_approved'
                    mapping['approved_at'] = datetime.utcnow().isoformat()
                    auto_approved.append(mapping)
            
            self.pending_reviews.extend(review_needed)
            self.approved_mappings.extend(auto_approved)
            
            logger.info(f"Queued {len(review_needed)} mappings for review, auto-approved {len(auto_approved)}")
            
            return review_needed
            
        except Exception as e:
            logger.error(f"Error queuing mappings for review: {e}")
            raise
    
    def start_review_interface(self):
        """Start the Streamlit-based review interface"""
        try:
            logger.info("Starting human review interface")
            
            # Save current state
            self._save_review_state()
            
            # Note: In a real application, you would start Streamlit in a separate process
            # For now, we'll provide instructions on how to run it
            review_script_path = self._create_review_script()
            
            logger.info(f"Review interface script created at: {review_script_path}")
            logger.info("To start the review interface, run:")
            logger.info(f"streamlit run {review_script_path}")
            
            return review_script_path
            
        except Exception as e:
            logger.error(f"Error starting review interface: {e}")
            raise
    
    def _create_review_script(self) -> str:
        """Create a Streamlit script for the review interface"""
        script_content = '''
import streamlit as st
import json
import os
from datetime import datetime

st.set_page_config(page_title="Schema Mapping Review", layout="wide")

def load_review_data():
    """Load pending reviews from file"""
    try:
        if os.path.exists("review_state.json"):
            with open("review_state.json", "r") as f:
                return json.load(f)
        return {"pending_reviews": [], "approved_mappings": [], "rejected_mappings": []}
    except Exception as e:
        st.error(f"Error loading review data: {e}")
        return {"pending_reviews": [], "approved_mappings": [], "rejected_mappings": []}

def save_review_data(data):
    """Save review data to file"""
    try:
        with open("review_state.json", "w") as f:
            json.dump(data, f, indent=2)
        return True
    except Exception as e:
        st.error(f"Error saving review data: {e}")
        return False

def main():
    st.title("🔍 Schema Mapping Review Interface")
    
    # Load data
    review_data = load_review_data()
    pending_reviews = review_data.get("pending_reviews", [])
    approved_mappings = review_data.get("approved_mappings", [])
    rejected_mappings = review_data.get("rejected_mappings", [])
    
    # Sidebar statistics
    st.sidebar.header("📊 Review Statistics")
    st.sidebar.metric("Pending Reviews", len(pending_reviews))
    st.sidebar.metric("Approved Mappings", len(approved_mappings))
    st.sidebar.metric("Rejected Mappings", len(rejected_mappings))
    
    if not pending_reviews:
        st.success("🎉 No mappings pending review!")
        
        # Show approved mappings
        if approved_mappings:
            st.header("✅ Approved Mappings")
            for i, mapping in enumerate(approved_mappings):
                with st.expander(f"Mapping {i+1}: {mapping.get('source_columns', [])} → {mapping.get('destination_table', 'N/A')}"):
                    st.json(mapping)
        
        return
    
    # Main review interface
    st.header(f"📋 Review Queue ({len(pending_reviews)} items)")
    
    # Select mapping to review
    if "current_review_index" not in st.session_state:
        st.session_state.current_review_index = 0
    
    current_index = st.session_state.current_review_index
    
    if current_index >= len(pending_reviews):
        st.session_state.current_review_index = 0
        current_index = 0
    
    if pending_reviews:
        current_mapping = pending_reviews[current_index]
        
        # Navigation
        col1, col2, col3 = st.columns([1, 2, 1])
        with col1:
            if st.button("⬅️ Previous") and current_index > 0:
                st.session_state.current_review_index -= 1
                st.rerun()
        
        with col2:
            st.write(f"Reviewing {current_index + 1} of {len(pending_reviews)}")
        
        with col3:
            if st.button("➡️ Next") and current_index < len(pending_reviews) - 1:
                st.session_state.current_review_index += 1
                st.rerun()
        
        # Display current mapping
        st.subheader(f"Mapping Review")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.write("**Source Information:**")
            st.write(f"• Source Columns: {current_mapping.get('source_columns', [])}")
            st.write(f"• Confidence: {current_mapping.get('confidence', 0.0):.2f}")
            
        with col2:
            st.write("**Proposed Mapping:**")
            st.write(f"• Destination Table: {current_mapping.get('destination_table', 'N/A')}")
            st.write(f"• Destination Columns: {current_mapping.get('destination_columns', [])}")
        
        st.write("**Rationale:**")
        st.write(current_mapping.get('rationale', 'No rationale provided'))
        
        # Column mappings
        if current_mapping.get('column_mappings'):
            st.write("**Column Mappings:**")
            for source_col, dest_col in current_mapping['column_mappings'].items():
                st.write(f"• {source_col} → {dest_col}")
        
        # Transform information
        if current_mapping.get('transform'):
            st.write("**Required Transform:**")
            st.write(current_mapping['transform'])
        
        # Review actions
        st.subheader("Review Actions")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            if st.button("✅ Approve", type="primary", use_container_width=True):
                # Approve mapping
                approved_mapping = current_mapping.copy()
                approved_mapping['review_status'] = 'approved'
                approved_mapping['approved_at'] = datetime.now().isoformat()
                approved_mapping['approved_by'] = 'human_reviewer'
                
                approved_mappings.append(approved_mapping)
                pending_reviews.pop(current_index)
                
                # Save and refresh
                save_review_data({
                    "pending_reviews": pending_reviews,
                    "approved_mappings": approved_mappings,
                    "rejected_mappings": rejected_mappings
                })
                
                st.success("Mapping approved!")
                st.rerun()
        
        with col2:
            if st.button("❌ Reject", type="secondary", use_container_width=True):
                # Reject mapping
                rejected_mapping = current_mapping.copy()
                rejected_mapping['review_status'] = 'rejected'
                rejected_mapping['rejected_at'] = datetime.now().isoformat()
                rejected_mapping['rejected_by'] = 'human_reviewer'
                
                rejected_mappings.append(rejected_mapping)
                pending_reviews.pop(current_index)
                
                # Save and refresh
                save_review_data({
                    "pending_reviews": pending_reviews,
                    "approved_mappings": approved_mappings,
                    "rejected_mappings": rejected_mappings
                })
                
                st.warning("Mapping rejected!")
                st.rerun()
        
        with col3:
            if st.button("✏️ Edit", use_container_width=True):
                st.session_state.editing_mode = True
        
        # Edit mode
        if st.session_state.get('editing_mode', False):
            st.subheader("Edit Mapping")
            
            with st.form("edit_mapping_form"):
                new_dest_table = st.text_input("Destination Table", value=current_mapping.get('destination_table', ''))
                new_dest_columns = st.text_input("Destination Columns (comma-separated)", 
                                                value=', '.join(current_mapping.get('destination_columns', [])))
                new_transform = st.text_area("Transform", value=current_mapping.get('transform', '') or '')
                new_rationale = st.text_area("Rationale", value=current_mapping.get('rationale', ''))
                
                col1, col2 = st.columns(2)
                with col1:
                    if st.form_submit_button("💾 Save Changes", type="primary"):
                        # Update mapping
                        updated_mapping = current_mapping.copy()
                        updated_mapping['destination_table'] = new_dest_table
                        updated_mapping['destination_columns'] = [col.strip() for col in new_dest_columns.split(',') if col.strip()]
                        updated_mapping['transform'] = new_transform if new_transform else None
                        updated_mapping['rationale'] = new_rationale
                        updated_mapping['review_status'] = 'approved'
                        updated_mapping['approved_at'] = datetime.now().isoformat()
                        updated_mapping['approved_by'] = 'human_reviewer'
                        updated_mapping['manually_edited'] = True
                        
                        approved_mappings.append(updated_mapping)
                        pending_reviews.pop(current_index)
                        
                        # Save and refresh
                        save_review_data({
                            "pending_reviews": pending_reviews,
                            "approved_mappings": approved_mappings,
                            "rejected_mappings": rejected_mappings
                        })
                        
                        st.session_state.editing_mode = False
                        st.success("Mapping updated and approved!")
                        st.rerun()
                
                with col2:
                    if st.form_submit_button("❌ Cancel"):
                        st.session_state.editing_mode = False
                        st.rerun()

if __name__ == "__main__":
    main()
'''
        
        script_path = "review_interface.py"
        with open(script_path, 'w') as f:
            f.write(script_content)
        
        return script_path
    
    def _save_review_state(self):
        """Save current review state to file"""
        try:
            state = {
                "pending_reviews": self.pending_reviews,
                "approved_mappings": self.approved_mappings,
                "rejected_mappings": self.rejected_mappings,
                "last_updated": datetime.utcnow().isoformat()
            }
            
            with open("review_state.json", "w") as f:
                json.dump(state, f, indent=2)
            
            logger.info("Review state saved successfully")
            
        except Exception as e:
            logger.error(f"Error saving review state: {e}")
            raise
    
    def load_review_state(self):
        """Load review state from file"""
        try:
            if os.path.exists("review_state.json"):
                with open("review_state.json", "r") as f:
                    state = json.load(f)
                
                self.pending_reviews = state.get("pending_reviews", [])
                self.approved_mappings = state.get("approved_mappings", [])
                self.rejected_mappings = state.get("rejected_mappings", [])
                
                logger.info("Review state loaded successfully")
            else:
                logger.info("No existing review state found")
                
        except Exception as e:
            logger.error(f"Error loading review state: {e}")
            raise
    
    def get_approved_mappings(self) -> List[Dict[str, Any]]:
        """Get all approved mappings"""
        return self.approved_mappings
    
    def get_review_statistics(self) -> Dict[str, int]:
        """Get review statistics"""
        return {
            "pending_reviews": len(self.pending_reviews),
            "approved_mappings": len(self.approved_mappings),
            "rejected_mappings": len(self.rejected_mappings),
            "total_reviews": len(self.pending_reviews) + len(self.approved_mappings) + len(self.rejected_mappings)
        }
    
    def export_approved_mappings(self, output_path: str):
        """Export approved mappings to JSON file"""
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            export_data = {
                "approved_mappings": self.approved_mappings,
                "export_timestamp": datetime.utcnow().isoformat(),
                "total_count": len(self.approved_mappings)
            }
            
            with open(output_path, 'w') as f:
                json.dump(export_data, f, indent=2)
            
            logger.info(f"Approved mappings exported to: {output_path}")
            
        except Exception as e:
            logger.error(f"Error exporting approved mappings: {e}")
            raise
    
    async def process_command_line_review(self, mappings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Simple command-line based review for mappings
        Alternative to Streamlit interface
        
        Args:
            mappings: List of mappings to review
            
        Returns:
            List of approved mappings
        """
        try:
            logger.info(f"Starting command-line review for {len(mappings)} mappings")
            
            approved = []
            
            for i, mapping in enumerate(mappings):
                print(f"\n--- Mapping {i+1} of {len(mappings)} ---")
                print(f"Source Columns: {mapping.get('source_columns', [])}")
                print(f"Destination Table: {mapping.get('destination_table', 'N/A')}")
                print(f"Destination Columns: {mapping.get('destination_columns', [])}")
                print(f"Confidence: {mapping.get('confidence', 0.0):.2f}")
                print(f"Rationale: {mapping.get('rationale', 'No rationale')}")
                
                if mapping.get('column_mappings'):
                    print("Column Mappings:")
                    for src, dst in mapping['column_mappings'].items():
                        print(f"  {src} → {dst}")
                
                while True:
                    choice = input("\nApprove this mapping? (y/n/s to skip): ").strip().lower()
                    
                    if choice == 'y':
                        mapping['review_status'] = 'approved'
                        mapping['approved_at'] = datetime.utcnow().isoformat()
                        mapping['approved_by'] = 'human_reviewer'
                        approved.append(mapping)
                        print("✅ Mapping approved")
                        break
                    elif choice == 'n':
                        mapping['review_status'] = 'rejected'
                        mapping['rejected_at'] = datetime.utcnow().isoformat()
                        mapping['rejected_by'] = 'human_reviewer'
                        print("❌ Mapping rejected")
                        break
                    elif choice == 's':
                        print("⏭️ Mapping skipped")
                        break
                    else:
                        print("Please enter 'y' for yes, 'n' for no, or 's' to skip")
            
            self.approved_mappings.extend(approved)
            logger.info(f"Command-line review completed. Approved {len(approved)} mappings")
            
            return approved
            
        except Exception as e:
            logger.error(f"Error in command-line review: {e}")
            raise
