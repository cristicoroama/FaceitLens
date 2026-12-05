import AnimatedList from "./AnimatedList.jsx";

export default function SiteList({ items, renderItem, onItemSelect, itemClassName = "", stagger = 0.04, ...rest }) {
  return (
    <AnimatedList
      items={items}
      renderItem={renderItem}
      onItemSelect={onItemSelect}
      theme="site"
      frame={false}
      showGradients={false}
      displayScrollbar={false}
      maxHeight="none"
      width="100%"
      gap={6}
      radius={12}
      animation="pop"
      animateOnce
      stagger={stagger}
      enableArrowNavigation={false}
      itemClassName={`site-list-item ${itemClassName}`.trim()}
      {...rest}
    />
  );
}
