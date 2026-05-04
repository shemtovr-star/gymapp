"""
GymApp Presenter — MVP Pattern
All data operations go through the FastAPI server (HTTP requests).
No direct DB access from the desktop app.
"""

# Imports: HTTP library, our data models, and date utility
import requests
from model import Workout, Exercise
from datetime import date

# Server URL constant - used in all HTTP requests
SERVER_URL = "http://localhost:8000"


class WorkoutPresenter:

    # Initialize the Presenter with a reference to the View, user ID, and empty chat history
    def __init__(self, view, user_id=1):
        self.view = view
        self.user_id = user_id
        self.current_chat_messages = []
        # refresh_all is called after init_pages in _on_success

    # Refresh all data: fetch workouts from server and update both the list and dashboard
    def refresh_all(self):
        workouts = self._get_workouts()
        self.view.display_workouts(workouts)
        self.view.display_dashboard(workouts)

    # Save a new workout to the server via POST request, with full error handling
    def save_workout(self, exercises, notes, workout_date=None):
        if not exercises:
            self.view.show_error("Please add at least one exercise.")
            return
        try:
            # Convert each exercise dict and cast strings to numbers
            exercise_list = []
            for e in exercises:
                exercise_list.append({
                    "name": e["name"], "muscle_group": e["muscle_group"],
                    "sets": int(e["sets"]), "reps": int(e["reps"]), "weight": float(e["weight"])
                })

            # Build the payload - use today's date if none provided
            payload = {
                "user_id": self.user_id,
                "date": workout_date if workout_date else str(date.today()),
                "exercises": exercise_list, "notes": notes or ""
            }

            # Send POST request to server, raise exception on HTTP error codes
            resp = requests.post(f"{SERVER_URL}/workouts", json=payload, timeout=10)
            resp.raise_for_status()
            self.view.show_success("Workout saved! 💪")
            self.refresh_all()

        # Handle three types of errors: invalid input, no connection, and other failures
        except ValueError:
            self.view.show_error("Please enter valid numbers for sets, reps and weight.")
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server. Make sure the server is running.")
        except Exception as e:
            self.view.show_error(f"Error saving workout: {str(e)}")

    # Update an existing workout via PUT request - workout.id identifies which one to update
    def update_workout(self, workout):
        try:
            # Convert Exercise objects to dicts for JSON serialization
            exercise_list = [
                {"name": e.name, "muscle_group": e.muscle_group,
                 "sets": e.sets, "reps": e.reps, "weight": e.weight}
                for e in workout.exercises
            ]
            payload = {"date": workout.date, "exercises": exercise_list, "notes": workout.notes or ""}

            # Send PUT request - REST standard for updates
            resp = requests.put(f"{SERVER_URL}/workouts/{workout.id}", json=payload, timeout=10)
            resp.raise_for_status()
            self.view.show_success("Workout updated! ✅")
            self.refresh_all()
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server.")
        except Exception as e:
            self.view.show_error(f"Error updating workout: {str(e)}")

    # Delete a workout from the server using its ID
    def delete_workout(self, workout_id):
        try:
            resp = requests.delete(f"{SERVER_URL}/workouts/{workout_id}", timeout=10)
            resp.raise_for_status()
            self.view.show_success("Workout deleted.")
            self.refresh_all()
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server.")
        except Exception as e:
            self.view.show_error(f"Error deleting workout: {str(e)}")

    # Private method: fetch all workouts for the current user from the server
    def _get_workouts(self):
        try:
            # GET request with user_id as query parameter (e.g. /workouts?user_id=1)
            resp = requests.get(f"{SERVER_URL}/workouts", params={"user_id": self.user_id}, timeout=10)
            resp.raise_for_status()

            # Convert JSON response into Workout and Exercise objects
            workouts = []
            for w in resp.json():
                exercises = [
                    Exercise(name=e["name"], muscle_group=e["muscle_group"],
                             sets=e["sets"], reps=e["reps"], weight=e["weight"])
                    for e in w["exercises"]
                ]
                workouts.append(Workout(id=w["id"], date=w["date"],
                                        exercises=exercises, notes=w.get("notes", "")))
            return workouts

        # On error: show message to user OR log for debugging, return empty list to avoid crashes
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server. Make sure the server is running.")
            return []
        except Exception as e:
            print(f"Error fetching workouts: {e}")
            return []

    # Ask the AI to analyze the user's workout progress and trends
    def analyze_progress(self):
        workouts = self._get_workouts()
        if not workouts:
            self.view.show_error("No workouts found. Add some workouts first!")
            return
        try:
            # Send all workouts to AI endpoint - longer timeout because AI takes time
            payload = {"workouts": [self._workout_to_dict(w) for w in workouts]}
            resp = requests.post(f"{SERVER_URL}/ai/analyze", json=payload, timeout=30)
            resp.raise_for_status()
            self.view.show_ai_result("📈 Progress Analysis", resp.json()["result"])
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server.")

    # Ask the AI to generate a personalized workout for today based on user history
    def generate_today_workout(self):
        try:
            workouts = self._get_workouts()
            payload = {"workouts": [self._workout_to_dict(w) for w in workouts]}
            resp = requests.post(f"{SERVER_URL}/ai/generate", json=payload, timeout=30)
            resp.raise_for_status()
            self.view.show_ai_result("🤖 Today's Workout", resp.json()["result"])
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server.")

    # Send a chat message to the AI Coach - keeps full conversation history for context
    def send_chat_message(self, user_message):
        self.current_chat_messages.append({"role": "user", "content": user_message})
        try:
            # Send message history + workouts so the AI has full context
            workouts = self._get_workouts()
            payload = {
                "messages": self.current_chat_messages,
                "workouts": [self._workout_to_dict(w) for w in workouts]
            }
            resp = requests.post(f"{SERVER_URL}/ai/chat", json=payload, timeout=30)
            resp.raise_for_status()

            # Save AI response to history and display both sides of the conversation
            response = resp.json()["result"]
            self.current_chat_messages.append({"role": "assistant", "content": response})
            self.view.display_chat_message("You", user_message, is_user=True)
            self.view.display_chat_message("AI Coach", response, is_user=False)
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server.")

    # Start a fresh chat - clear history and clear the UI
    def new_chat(self):
        self.current_chat_messages = []
        self.view.clear_chat()

    # Save the current chat to the database with a custom title
    def save_current_chat(self, title):
        if not self.current_chat_messages:
            self.view.show_error("No chat to save!")
            return
        try:
            payload = {"user_id": self.user_id, "title": title, "messages": self.current_chat_messages}
            resp = requests.post(f"{SERVER_URL}/chats", json=payload, timeout=10)
            resp.raise_for_status()
            self.view.load_saved_chats(self.get_saved_chats())
            self.view.show_success("Chat saved! 💾")
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server.")

    # Delete a saved chat by ID and refresh the list
    def delete_chat(self, chat_id):
        try:
            resp = requests.delete(f"{SERVER_URL}/chats/{chat_id}", timeout=10)
            resp.raise_for_status()
            self.view.load_saved_chats(self.get_saved_chats())
        except requests.exceptions.ConnectionError:
            self.view.show_error("Cannot connect to server.")

    # Load a saved chat back into the UI - replays all messages
    def load_chat(self, messages):
        self.current_chat_messages = messages
        self.view.clear_chat()
        for msg in messages:
            is_user = msg["role"] == "user"
            self.view.display_chat_message(
                "You" if is_user else "AI Coach", msg["content"], is_user=is_user)

    # Fetch all saved chats for the current user from the server
    def get_saved_chats(self):
        try:
            resp = requests.get(f"{SERVER_URL}/chats", params={"user_id": self.user_id}, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except Exception:
            return []

    # Helper method: convert a Workout object into a dict for JSON serialization
    def _workout_to_dict(self, workout):
        return {
            "id": workout.id, "date": workout.date,
            "exercises": [
                {"name": e.name, "muscle_group": e.muscle_group,
                 "sets": e.sets, "reps": e.reps, "weight": e.weight}
                for e in workout.exercises
            ],
            "notes": workout.notes or ""
        }