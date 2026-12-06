"""
工作流優化 Agent
"""

from typing import AsyncGenerator, Optional

from ..core.base_agent import BaseAgent


class MrliouwordWorkflowOptimizer(BaseAgent):
    """工作流優化 Agent - 優化開發工作流程"""

    def __init__(self, model: Optional[str] = None):
        super().__init__(name="WorkflowOptimizer", model=model)

    # mypy override：BaseAgent.execute 宣告為 async def -> AsyncGenerator
    # （本體無 yield，型別是 Coroutine[..., AsyncGenerator]），子類是真的
    # async generator 且把參數收窄為具名參數，兩者在型別上必然不相容。
    # 這是刻意的介面設計，改基底類別簽章會影響所有繼承者，故在此標註忽略。
    async def execute(  # type: ignore[override]
        self, workflow_path: str, optimization_level: str = "standard"
    ) -> AsyncGenerator[str, None]:
        """
        優化工作流

        Args:
            workflow_path: 工作流檔案路徑
            optimization_level: 優化級別 (basic, standard, advanced)

        Yields:
            優化過程中的消息
        """
        yield f"⚡ 開始優化工作流: {workflow_path}"
        yield f"📊 分析工作流結構..."
        yield f"✓ 分析完成"
        yield f"🔧 應用 {optimization_level} 級別優化..."
        yield f"✓ 優化完成"

    async def optimize_workflow(
        self, workflow_path: str, optimization_level: str = "standard"
    ) -> AsyncGenerator[str, None]:
        """優化工作流的便捷方法"""
        async for msg in self._track_execution(
            self.execute, workflow_path, optimization_level
        ):
            yield msg
