import asyncio
import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

import requests
from chromadb.api import Collection

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

class LLMUtils:
    def __init__(self, base_url: str, model_name: str):
        self.base_url = base_url
        self.model_name = model_name
        logger.info(f"Initialized LLM interface with model: {model_name}")

    def generate_response(
        self, prompt: str, system_prompt: Optional[str] = None
    ) -> str:
        try:
            url = f"{self.base_url}/api/generate"
            payload = {"model": self.model_name, "prompt": prompt, "stream": False}
            if system_prompt:
                payload["system"] = system_prompt
            response = requests.post(url, json=payload)
            response.raise_for_status()
            return response.json().get("response", "")
        except Exception as e:
            logger.error(f"Error generating LLM response: {e}", exc_info=True)
            return f"I encountered an error while processing your request. Error: {str(e)}"

class BaseAgent:
    def __init__(self, llm_utils: LLMUtils):
        self.llm_utils = llm_utils

    async def process(
        self, query: str, conversation_history: List[Dict[str, Any]] = None
    ) -> str:
        raise NotImplementedError("Subclasses must implement this method")

class RouterAgent(BaseAgent):
    def __init__(self, llm_utils: LLMUtils):
        super().__init__(llm_utils)
        self.system_prompt = """
        You are a highly intelligent query routing agent. Your PRIMARY and MOST IMPORTANT task is to determine if a user's query contains multiple distinct questions.

        1.  **Analyze the query for multiple intents.** Look for keywords like "and", "also", "in addition to", or questions about completely different topics (e.g., an error and a billing question).
        2.  **If you detect more than one intent, you MUST use the 'multi_part' format.** Do not try to pick just one category.
        3.  **If there is only one clear intent,** classify it into one of the single categories: Product, Technical, Billing, Account, General.
        4.  **ALWAYS respond with a single, valid JSON object and nothing else.** Do not add any explanatory text before or after the JSON.

        **JSON OUTPUT FORMATS:**

        **For a single query:**
        {
            "classification": "Product" or "Technical" or "Billing" or "Account" or "General",
            "confidence": 0.9,
            "requires_clarification": false
        }
        
        **For a multi-part query:**
        {
            "multi_part": true,
            "parts": [
                {
                    "query_part": "The first question extracted from the query",
                    "classification": "Appropriate category for the first part"
                },
                {
                    "query_part": "The second question extracted from the query",
                    "classification": "Appropriate category for the second part"
                }
            ]
        }

        **Example:**
        User Query: "I'm getting error E5678 and also want to know about order ORD-12345."
        Your Response:
        {
            "multi_part": true,
            "parts": [
                {
                    "query_part": "I'm getting error E5678",
                    "classification": "Technical"
                },
                {
                    "query_part": "I want to know about order ORD-12345",
                    "classification": "Billing"
                }
            ]
        }
        """
    def process_sync(self, query: str, conversation_history: List[Dict[str, Any]] = None) -> Dict[str, Any]:
        prompt = f"Please classify the following query:\n\n{query}"
        response = self.llm_utils.generate_response(prompt, self.system_prompt)
        cleaned_response = self._clean_json_response(response)
        try:
            result = json.loads(cleaned_response)
            return self._validate_response_structure(result)
        except (json.JSONDecodeError, ValueError) as e:
            logger.error(f"Router agent JSON parsing or validation failed for response: {cleaned_response}", exc_info=True)
            return self._safe_fallback_response(query)

    def _clean_json_response(self, response: str) -> str:
        response = response.strip().replace('```json', '').replace('```', '')
        start = response.find('{')
        end = response.rfind('}') + 1
        return response[start:end] if start != -1 and end != 0 else ""

    def _validate_response_structure(self, result: Dict) -> Dict:
        if "multi_part" in result and result.get("multi_part"):
            if not ("parts" in result and isinstance(result["parts"], list)):
                raise ValueError("Invalid multi-part structure")
            for part in result.get("parts", []):
                if not ("query_part" in part and "classification" in part):
                    raise ValueError("Invalid part structure in multi-part response")
        else:
            if not ("classification" in result and "confidence" in result and "requires_clarification" in result):
                raise ValueError("Missing required fields in single-part response")
        return result

    def _safe_fallback_response(self, query: str) -> Dict:
        logger.warning(f"Using fallback classification for query: {query}")
        return {
            "classification": "General", "confidence": 0.5, "requires_clarification": True,
            "clarification_question": "I'm sorry, I had trouble understanding your request. Could you please rephrase it?",
        }

class ProductSpecialistAgent(BaseAgent):
    def __init__(
        self, llm_utils: LLMUtils, product_catalog: Dict[str, Any],
        faqs: Dict[str, Any], vector_db: Collection
    ):
        super().__init__(llm_utils)
        self.product_catalog = product_catalog
        self.faqs = faqs
        self.vector_db = vector_db
        self.system_prompt = """You are a Product Specialist Agent for TechSolutions customer support.
        You're an expert on TechSolutions products, features, pricing, and plans.
        
        When responding to customer queries:
        1. Be accurate and specific about product features and pricing
        2. Compare products when relevant to help customers choose
        3. Highlight benefits and use cases for specific products
        4. If you don't know something, say so rather than guessing
        
        Keep your responses friendly, concise, and focused on answering the customer's specific question.
        """

    def _retrieve_relevant_information(self, query: str) -> str:
        try:
            results = self.vector_db.query(query_texts=[query], n_results=3)
            return "\n\n".join(results.get("documents", [[]])[0])
        except Exception:
            logger.error("Error retrieving from vector DB for Product Agent", exc_info=True)
            return ""

    async def process(
        self, query: str, conversation_history: List[Dict[str, Any]] = None
    ) -> str:
        relevant_info = self._retrieve_relevant_information(query)
        prompt = f"Customer query: {query}\n\nRelevant information:\n{relevant_info}\n\nPlease provide a helpful response based ONLY on the information provided."
        return self.llm_utils.generate_response(prompt, self.system_prompt)

class TechnicalSupportAgent(BaseAgent):
    def __init__(self, llm_utils: LLMUtils, tech_docs: str, vector_db: Collection):
        super().__init__(llm_utils)
        self.tech_docs = tech_docs
        self.vector_db = vector_db
        self.system_prompt = """ You are a Technical Support Agent for TechSolutions customer support.
        You're an expert in troubleshooting TechSolutions products and resolving technical issues.
        
        When responding to customer queries:
        1. Identify the specific issue or error described
        2. Provide step-by-step troubleshooting instructions
        3. Reference relevant documentation when applicable
        4. Suggest preventive measures for future reference
        
        Keep your responses clear, structured, and focused on resolving the customer's technical problem.
        """
    def _retrieve_troubleshooting_info(self, query: str) -> str:
        try:
            results = self.vector_db.query(query_texts=[query], n_results=3)
            return "\n\n".join(results.get("documents", [[]])[0])
        except Exception:
            logger.error("Error retrieving from vector DB for Technical Agent", exc_info=True)
            return ""

    async def _call_diagnostic_api(self, issue_description: str) -> Dict[str, Any]:
        try:
            response = await asyncio.to_thread(
                requests.post, "http://localhost:8000/api/diagnose",
                json={"description": issue_description}
            )
            response.raise_for_status()
            return response.json()
        except Exception:
            logger.error("Error calling diagnostic API", exc_info=True)
            return {}

    async def process(
        self, query: str, conversation_history: List[Dict[str, Any]] = None
    ) -> str:
        relevant_info = self._retrieve_troubleshooting_info(query)
        diagnostic_info = await self._call_diagnostic_api(query)
        diagnostic_text = ""
        if diagnostic_info and diagnostic_info.get("solutions"):
            solutions = "\n".join([f"- {s}" for s in diagnostic_info["solutions"]])
            diagnostic_text = f"Diagnostic System results for '{diagnostic_info.get('name')}':\nSuggested solutions:\n{solutions}"
        prompt = f"Customer query: {query}\n\nRelevant troubleshooting information:\n{relevant_info}\n\n{diagnostic_text}\n\nPlease provide a helpful and consolidated response to resolve this technical issue."
        return self.llm_utils.generate_response(prompt, self.system_prompt)

class OrderBillingAgent(BaseAgent):
    def __init__(self, llm_utils: LLMUtils, product_catalog: Dict[str, Any]):
        super().__init__(llm_utils)
        self.product_catalog = product_catalog
        self.system_prompt = """You are an Order and Billing Agent for TechSolutions customer support.
        You're an expert in handling inquiries about orders, invoices, payments, and subscriptions.
        
        When responding to customer queries:
        1. Be precise about order status, payment information, and subscription details
        2. Explain billing charges clearly and transparently
        3. Outline available payment options and subscription changes when relevant
        4. Maintain a professional and reassuring tone
        
        Keep your responses clear, specific, and focused on addressing the customer's billing-related questions."""
    async def _get_api_details(self, entity_id: str, entity_type: str) -> Dict[str, Any]:
        api_path = "orders" if entity_type == "order" else "accounts"
        try:
            url = f"http://localhost:8000/api/{api_path}/{entity_id}"
            response = await asyncio.to_thread(requests.get, url)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 404:
                logger.warning(f"{entity_type.capitalize()} not found: {entity_id}")
            else:
                logger.error(f"API error retrieving {entity_type} {entity_id}", exc_info=True)
            return {"error": f"{entity_type.capitalize()} not found."}
        except Exception:
            logger.error(f"Generic error retrieving {entity_type} {entity_id}", exc_info=True)
            return {"error": f"Could not retrieve {entity_type} details."}

    async def process(
        self, query: str, conversation_history: List[Dict[str, Any]] = None
    ) -> str:
        order_match = re.search(r"ORD-\d+", query, re.IGNORECASE)
        account_match = re.search(r"ACC-\d+", query, re.IGNORECASE)
        api_info = ""
        if order_match:
            order_id = order_match.group(0)
            order_details = await self._get_api_details(order_id, "order")
            api_info += f"Order information for {order_id}:\n{json.dumps(order_details, indent=2)}\n\n"
        if account_match:
            account_id = account_match.group(0)
            account_details = await self._get_api_details(account_id, "account")
            api_info += f"Account information for {account_id}:\n{json.dumps(account_details, indent=2)}\n\n"
        prompt = f"Customer query: {query}\n\nRelevant Data from our systems:\n{api_info}\nPlease provide a helpful response to this billing or order question using ONLY the data provided."
        return self.llm_utils.generate_response(prompt, self.system_prompt)

class AccountManagementAgent(BaseAgent):
    def __init__(self, llm_utils: LLMUtils):
        super().__init__(llm_utils)
        self.system_prompt =  """
        You are an Account Management Agent for TechSolutions customer support.
        You are an expert in handling account queries, including user management, subscription details, and available user slots.
        
        When responding to customer queries:
        1. Confirm the action requested (e.g., adding users).
        2. Retrieve account details to check the current subscription tier and available user slots.
        3. Provide step-by-step instructions for adding new users.
        4. Offer additional suggestions if the account has reached its user limit.
        
        Keep your responses clear, structured, and detailed.
        """
    async def _get_account_info(self, account_id: str) -> Dict[str, Any]:
        try:
            url = f"http://localhost:8000/api/accounts/{account_id}"
            response = await asyncio.to_thread(requests.get, url)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError:
            logger.warning(f"Account API call failed for {account_id}", exc_info=True)
            return {"error": "Account not found."}
        except Exception:
            logger.error(f"Generic error retrieving account {account_id}", exc_info=True)
            return {"error": "Could not retrieve account details."}

    async def process(
        self, query: str, conversation_history: List[Dict[str, Any]] = None
    ) -> str:
        account_match = re.search(r"ACC-\d+", query, re.IGNORECASE)
        account_id = account_match.group(0) if account_match else "ACC-1111"
        
        account_info = await self._get_account_info(account_id)
        
        if "error" in account_info:
            return f"I'm sorry, I could not retrieve the details for account {account_id}. Please ensure the account ID is correct."

        subscription = account_info.get("subscription", {})
        plan = subscription.get("plan", "unknown")
        
        user_limit = 5
        if plan.lower() == "cm-pro":
            user_limit = 20
        elif plan.lower() == "cm-enterprise":
            user_limit = float("inf")
        
        current_user_count = len(account_info.get("users", []))
        available_slots = "unlimited" if user_limit == float("inf") else max(0, user_limit - current_user_count)
        
        response_template = (
            f"I have retrieved the details for account {account_id}.\n\n"
            f"- **Current Subscription Plan:** {plan.capitalize()}\n"
            f"- **Current User Count:** {current_user_count}\n"
            f"- **Available User Slots:** {available_slots}\n\n"
            f"To add new users, please follow these steps in your customer portal:\n"
            f"1. Navigate to **Admin > User Management**.\n"
            f"2. Click on **Add User**.\n"
            f"3. Enter the email addresses and select a role for the new users.\n"
            f"4. Click **Send Invitation**."
        )
        return response_template

class AgentOrchestrator:
    def __init__(
        self, llm_utils: LLMUtils, knowledge_base: Dict[str, Any],
        vector_db: Dict[str, Collection]
    ):
        self.llm_utils = llm_utils
        self.conversations: Dict[str, List[Dict]] = {}
        self.router_agent = RouterAgent(llm_utils)
        self.product_agent = ProductSpecialistAgent(
            llm_utils, knowledge_base["product_catalog"],
            knowledge_base["faqs"], vector_db["products"]
        )
        self.technical_agent = TechnicalSupportAgent(
            llm_utils, knowledge_base["tech_docs"], vector_db["technical"]
        )
        self.billing_agent = OrderBillingAgent(llm_utils, knowledge_base["product_catalog"])
        self.account_agent = AccountManagementAgent(llm_utils)
        logger.info("Agent Orchestrator initialized with all agents")

    async def process_query(
        self, query: str, conversation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        conv_id = conversation_id or f"conv_{int(time.time())}"
        if conv_id not in self.conversations:
            self.conversations[conv_id] = []
        
        conversation_history = self.conversations[conv_id]
        routing_result = self.router_agent.process_sync(query, conversation_history)
        
        final_response = ""
        agent_type = "orchestrator"

        if routing_result.get("multi_part"):
            responses = []
            for part in routing_result.get("parts", []):
                part_response = await self._dispatch_to_agent(
                    part["query_part"], part["classification"], conversation_history
                )
                responses.append(part_response)
            final_response = "\n\n---\n\n".join(responses)
            agent_type = "multiple"
        elif routing_result.get("requires_clarification"):
            final_response = routing_result.get("clarification_question", "Could you please provide more details?")
            agent_type = "router"
        else:
            classification = routing_result.get("classification", "General")
            final_response = await self._dispatch_to_agent(query, classification, conversation_history)
            agent_type = classification.lower()

        self.conversations[conv_id].append({"query": query, "response": final_response, "agent": agent_type})
        return {"response": final_response, "agent": agent_type, "conversation_id": conv_id}

    async def _dispatch_to_agent(
        self, query: str, classification: str,
        conversation_history: List[Dict[str, Any]]
    ) -> str:
        logger.info(f"Dispatching query to '{classification}' agent.")
        agent_map = {
            "Product": self.product_agent,
            "Technical": self.technical_agent,
            "Billing": self.billing_agent,
            "Account": self.account_agent,
        }
        agent = agent_map.get(classification)
        if agent:
            return await agent.process(query, conversation_history)
        else:
            prompt = f"Customer query: {query}\nPlease provide a helpful and friendly general response."
            system_prompt = "You are a general Customer Support Agent for TechSolutions."
            return self.llm_utils.generate_response(prompt, system_prompt)
    
    def add_account_management_agent(self):
        pass